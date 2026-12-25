# from email.policy import HTTP
import logging
from pathlib import Path
from typing import Annotated
from uuid import UUID

import pymupdf
from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from langchain_core.exceptions import OutputParserException
from openai import OpenAIError
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.resume import Resume
from app.schemas.resume import ResumeResponse
from app.services.ai_resume_service import (
    parse_resume_with_ai,
)
from app.services.resume_service import extract_text_from_pdf

logger = logging.getLogger(__name__)

router = APIRouter()

MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB


@router.post(
    "/upload",
    response_model=ResumeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_resume(
    file: Annotated[UploadFile, File()],
    db: Annotated[Session, Depends(get_db)],
):
    try:
        # Validate filename and extension
        filename = Path(file.filename or "").name

        if not filename or Path(filename).suffix.lower() != ".pdf":
            raise HTTPException(
                status_code=400,
                details="Only PDF file are allowed.",
            )

        # Read at most 5 MB + 1 byte
        pdf_bytes = await file.read(MAX_FILE_SIZE + 1)

        if not pdf_bytes:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is empty.",
            )

        if len(pdf_bytes) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File size must not exceed 5 MB.",
            )

        # Validate PDF Signature
        if not pdf_bytes.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=400,
                detail="Invalid PDF file.",
            )

        # Extract PDF text
        try:
            extracted_text = extract_text_from_pdf(pdf_bytes)
        except (pymupdf.FileDataError, RuntimeError):
            raise HTTPException(
                status_code=400,
                detail="Unable to read the PDF file.",
            )

        if not extracted_text:
            raise HTTPException(
                status_code=400,
                detail="No readable text found in the PDF.",
            )

        # Save resume to PostgreSQL
        resume = Resume(
            filename=filename,
            extracted_text=extracted_text,
            parsed_data={},
        )

        db.add(resume)
        db.commit()
        db.refresh(resume)

        return resume

    except HTTPException:
        raise

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Database error while saving the resume.",
        )

    finally:
        await file.close()


@router.post(
    "/{resume_id}/parse",
    response_model=ResumeResponse,
)
def parse_resume(
    resume_id: UUID,
    db: Annotated[Session, Depends(get_db)],
):
    # Step 1: Retrieve resume
    resume = db.get(Resume, resume_id)

    if resume is None:
        raise HTTPException(
            status_code=404,
            detail="Resume not found.",
        )

    # Step 2: Validate resume text
    resume_text = resume.extracted_text

    if not resume_text.strip():
        raise HTTPException(
            status_code=400,
            detail="Resume contains no readable text.",
        )

    if len(resume_text) > 100_000:
        raise HTTPException(
            status_code=413,
            detail="Resume text exceeds processing limit.",
        )

    # Step 3: Release the read transaction
    db.rollback()

    # Step 4: Process resume using AI
    try:
        parsed_resume = parse_resume_with_ai(resume_text)

    except OpenAIError:
        logger.error("OpenAI resume parsing request failed.")

        raise HTTPException(
            status_code=502,
            detail="AI provider request failed.",
        )

    except (
        ValidationError,
        OutputParserException,
        ValueError,
    ):
        raise HTTPException(
            status_code=502,
            detail="AI returned invalid resume data.",
        )

    except RuntimeError:
        raise HTTPException(
            status_code=503,
            detail="AI service is unavailable.",
        )

    # Step 5: Save structured data
    try:
        resume = db.get(Resume, resume_id)

        if resume is None:
            raise HTTPException(
                status_code=404,
                detail="Resume not found.",
            )

        resume.parsed_data = parsed_resume.model_dump(mode="json")

        resume.embedding = None
        resume.embedding_version = None

        db.commit()
        db.refresh(resume)

        return resume

    except SQLAlchemyError:
        db.rollback()

        logger.error("Failed to save parsed resume.")

        raise HTTPException(
            status_code=500,
            detail="Failed to save parsed resume.",
        )


@router.get(
    "/{resume_id}",
    response_model=ResumeResponse,
)
def get_resume(
    resume_id: UUID,
    db: Annotated[Session, Depends(get_db)],
):
    resume = db.get(Resume, resume_id)

    if resume is None:
        raise HTTPException(
            status_code=404,
            detail="Resume not found.",
        )

    return resume

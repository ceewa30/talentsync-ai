import logging
from copy import deepcopy
from pathlib import Path
from typing import Annotated
from uuid import UUID

import pymupdf
from fastapi import (
    APIRouter,
    File,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from langchain_core.exceptions import OutputParserException
from openai import OpenAIError
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.models.resume import Resume
from app.schemas.resume import ResumeResponse
from app.security.dependencies import (
    CurrentUser,
    DBSession,
    SecurityConfig,
)
from app.security.metrics import measure_ai_operation
from app.security.ownership import get_owned
from app.security.upload import validate_pdf_upload
from app.security.usage import reserve_ai_request
from app.services.ai_resume_service import parse_resume_with_ai
from app.services.resume_service import extract_text_from_pdf

logger = logging.getLogger(__name__)

router = APIRouter()

MAX_RESUME_TEXT_LENGTH = 100_000


@router.post(
    "/upload",
    response_model=ResumeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_resume(
    request: Request,
    db: DBSession,
    user: CurrentUser,
    file: Annotated[UploadFile, File()],
):
    try:
        # Reject unexpected multipart fields.
        form = await request.form()

        if set(form.keys()) != {"file"} or len(form.getlist("file")) != 1:
            raise HTTPException(
                status_code=422,
                detail="Unexpected upload form fields.",
            )

        # Validate the uploaded PDF.
        pdf_bytes = await validate_pdf_upload(file)

        filename = Path(file.filename or "").name

        # Extract PDF text.
        try:
            extracted_text = extract_text_from_pdf(pdf_bytes)

        except (pymupdf.FileDataError, RuntimeError) as exc:
            raise HTTPException(
                status_code=400,
                detail="Unable to read the PDF file.",
            ) from exc

        if not extracted_text or not extracted_text.strip():
            raise HTTPException(
                status_code=400,
                detail="No readable text found in the PDF.",
            )

        if len(extracted_text) > MAX_RESUME_TEXT_LENGTH:
            raise HTTPException(
                status_code=413,
                detail="Resume text exceeds processing limit.",
            )

        # Assign ownership from the authenticated user.
        resume = Resume(
            filename=filename,
            extracted_text=extracted_text,
            parsed_data={},
            owner_id=user.id,
        )

        db.add(resume)
        db.commit()
        db.refresh(resume)

        return resume

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError as exc:
        db.rollback()

        logger.error("Failed to save uploaded resume.")

        raise HTTPException(
            status_code=500,
            detail="Database error while saving the resume.",
        ) from exc

    finally:
        await file.close()


@router.post(
    "/{resume_id}/parse",
    response_model=ResumeResponse,
)
def parse_resume(
    resume_id: UUID,
    db: DBSession,
    user: CurrentUser,
    config: SecurityConfig,
):
    # Step 1: Verify ownership.
    owner_id = user.id

    resume = get_owned(
        db,
        Resume,
        resume_id,
        user,
    )

    resume_text = resume.extracted_text or ""
    parsed_snapshot = deepcopy(resume.parsed_data)

    # Step 2: Validate resume text.
    if not resume_text.strip():
        raise HTTPException(
            status_code=400,
            detail="Resume contains no readable text.",
        )

    if len(resume_text) > MAX_RESUME_TEXT_LENGTH:
        raise HTTPException(
            status_code=413,
            detail="Resume text exceeds processing limit.",
        )

    # Step 3: Release the read transaction.
    db.rollback()

    reserve_ai_request(
        db=db,
        user_id=owner_id,
        config=config,
    )

    # Step 4: Process resume using AI.
    try:
        with measure_ai_operation("resume_parse"):
            parsed_resume = parse_resume_with_ai(resume_text)

    except OpenAIError as exc:
        logger.error("OpenAI resume parsing request failed.")

        raise HTTPException(
            status_code=502,
            detail="AI provider request failed.",
        ) from exc

    except (
        ValidationError,
        OutputParserException,
        ValueError,
    ) as exc:
        raise HTTPException(
            status_code=502,
            detail="AI returned invalid resume data.",
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail="AI service is unavailable.",
        ) from exc

    # Step 5: Recheck ownership and lock the record.
    try:
        statement = (
            select(Resume)
            .where(
                Resume.id == resume_id,
                Resume.owner_id == owner_id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        resume = db.scalar(statement)

        if resume is None:
            raise HTTPException(
                status_code=404,
                detail="Resume not found.",
            )

        # Prevent overwriting data changed during the AI call.
        if (
            resume.extracted_text != resume_text
            or resume.parsed_data != parsed_snapshot
        ):
            raise HTTPException(
                status_code=409,
                detail="Resume changed. Parse the resume again.",
            )

        resume.parsed_data = parsed_resume.model_dump(mode="json")

        # Invalidate outdated embeddings.
        resume.embedding = None
        resume.embedding_version = None

        db.commit()
        db.refresh(resume)

        return resume

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError as exc:
        db.rollback()

        logger.error("Failed to save parsed resume.")

        raise HTTPException(
            status_code=500,
            detail="Failed to save parsed resume.",
        ) from exc


@router.get(
    "/{resume_id}",
    response_model=ResumeResponse,
)
def get_resume(
    resume_id: UUID,
    db: DBSession,
    user: CurrentUser,
):
    return get_owned(
        db,
        Resume,
        resume_id,
        user,
    )

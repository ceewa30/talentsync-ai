from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from openai import OpenAIError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.ai.embeddings import (
    EMBEDDING_DIMENSIONS,
    EMBEDDING_VERSION,
)
from app.database.connection import get_db
from app.models.job import Job
from app.models.resume import Resume
from app.schemas.parsed_job import ParsedJob
from app.schemas.parsed_resume import ParsedResume
from app.schemas.search import (
    EmbeddingResponse,
    JobSearchResult,
    SearchRequest,
)
from app.services.embedding_service import (
    build_job_text,
    build_resume_text,
    embed_text,
)
from app.services.search_service import search_jobs_by_vector

router = APIRouter()

DBSession = Annotated[Session, Depends(get_db)]


def generate_vector(text: str) -> list[float]:
    try:
        return embed_text(text)

    except OpenAIError as exc:
        raise HTTPException(
            status_code=502,
            detail="Embedding provider request failed.",
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail="Embedding service is unavailable.",
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail="Invalid embedding response.",
        ) from exc


def save_embedding(
    db: Session,
    model: type[Resume] | type[Job],
    record_id: UUID,
) -> EmbeddingResponse:

    record = db.get(model, record_id)

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Record not found.",
        )

    if not record.parsed_data:
        raise HTTPException(
            status_code=409,
            detail="Record must be parsed first.",
        )

    snapshot = record.parsed_data

    try:
        if isinstance(record, Resume):
            parsed_resume = ParsedResume.model_validate(snapshot)
            text = build_resume_text(parsed_resume)

        else:
            parsed_job = ParsedJob.model_validate(snapshot)
            text = build_job_text(parsed_job)

    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail="Invalid parsed data. Parse the record again.",
        ) from exc

    # Release the database transaction before OpenAI call.
    db.rollback()

    vector = generate_vector(text)

    try:
        record = db.get(
            model,
            record_id,
            populate_existing=True,
            with_for_update=True,
        )

        if record is None:
            raise HTTPException(
                status_code=404,
                detail="Record not found.",
            )

        if record.parsed_data != snapshot:
            db.rollback()

            raise HTTPException(
                status_code=409,
                detail="Record changed. Generate embedding again.",
            )

        record.embedding = vector
        record.embedding_version = EMBEDDING_VERSION

        db.commit()

    except SQLAlchemyError as exc:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Failed to save embedding.",
        ) from exc

    return EmbeddingResponse(
        record_id=record_id,
        dimensions=EMBEDDING_DIMENSIONS,
        embedding_version=EMBEDDING_VERSION,
    )


@router.post(
    "/resumes/{resume_id}/embedding",
    response_model=EmbeddingResponse,
)
def create_resume_embedding(
    resume_id: UUID,
    db: DBSession,
):
    return save_embedding(db, Resume, resume_id)


@router.post(
    "/jobs/{job_id}/embedding",
    response_model=EmbeddingResponse,
)
def create_job_embedding(
    job_id: UUID,
    db: DBSession,
):
    return save_embedding(db, Job, job_id)


@router.post(
    "/jobs",
    response_model=list[JobSearchResult],
)
def semantic_job_search(
    payload: SearchRequest,
    db: DBSession,
):
    vector = generate_vector(payload.query)

    return search_jobs_by_vector(
        db=db,
        vector=vector,
        limit=payload.limit,
    )


@router.get(
    "/resumes/{resume_id}/jobs",
    response_model=list[JobSearchResult],
)
def recommend_jobs(
    resume_id: UUID,
    db: DBSession,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
):
    resume = db.get(Resume, resume_id)

    if resume is None:
        raise HTTPException(
            status_code=404,
            detail="Resume not found.",
        )

    if resume.embedding is None or resume.embedding_version != EMBEDDING_VERSION:
        raise HTTPException(
            status_code=409,
            detail="Generate the resume embedding first.",
        )

    vector = [float(value) for value in resume.embedding]

    return search_jobs_by_vector(
        db=db,
        vector=vector,
        limit=limit,
    )

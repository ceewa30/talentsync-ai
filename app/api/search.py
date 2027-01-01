from copy import deepcopy
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from openai import OpenAIError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.ai.embeddings import (
    EMBEDDING_DIMENSIONS,
    EMBEDDING_VERSION,
)
from app.models.job import Job
from app.models.resume import Resume
from app.models.user import User
from app.schemas.parsed_job import ParsedJob
from app.schemas.parsed_resume import ParsedResume
from app.schemas.search import (
    EmbeddingResponse,
    JobSearchResult,
    SearchRequest,
)
from app.security.dependencies import (
    CurrentUser,
    DBSession,
    SecurityConfig,
    get_current_user,
)
from app.security.metrics import measure_ai_operation
from app.security.ownership import get_owned
from app.security.settings import SecuritySettings
from app.security.usage import reserve_ai_request
from app.services.embedding_service import (
    build_job_text,
    build_resume_text,
    embed_text,
)
from app.services.search_service import search_jobs_by_vector

router = APIRouter(
    prefix="/search",
    tags=["Semantic Search"],
    dependencies=[Depends(get_current_user)],
)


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
    owner_id: UUID,
    user: User,
    config: SecuritySettings,
) -> EmbeddingResponse:

    # Verify resource ownership before calling OpenAI.
    statement = select(model).where(
        model.id == record_id,
        model.owner_id == owner_id,
    )

    record = db.scalar(statement)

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

    snapshot = deepcopy(record.parsed_data)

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

    reserve_ai_request(
        db=db,
        user=user,
        config=config,
    )

    operation = "resume_embedding" if model is Resume else "job_embedding"

    with measure_ai_operation(operation):
        vector = generate_vector(text)

    try:
        # Recheck ownership and lock the record before saving.
        statement = (
            select(model)
            .where(
                model.id == record_id,
                model.owner_id == owner_id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        record = db.scalar(statement)

        if record is None:
            raise HTTPException(
                status_code=404,
                detail="Record not found.",
            )

        if record.parsed_data != snapshot:
            raise HTTPException(
                status_code=409,
                detail="Record changed. Generate embedding again.",
            )

        record.embedding = vector
        record.embedding_version = EMBEDDING_VERSION

        db.commit()

    except HTTPException:
        db.rollback()
        raise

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
    user: CurrentUser,
    config: SecurityConfig,
):
    return save_embedding(
        db=db,
        model=Resume,
        record_id=resume_id,
        user=user,
        owner_id=user.id,
        config=config,
    )


@router.post(
    "/jobs/{job_id}/embedding",
    response_model=EmbeddingResponse,
)
def create_job_embedding(
    job_id: UUID,
    db: DBSession,
    user: CurrentUser,
    config: SecurityConfig,
):
    return save_embedding(
        db=db,
        model=Job,
        record_id=job_id,
        user=user,
        owner_id=user.id,
        config=config,
    )


@router.post(
    "/jobs",
    response_model=list[JobSearchResult],
)
def semantic_job_search(
    payload: SearchRequest,
    db: DBSession,
    user: CurrentUser,
    config: SecurityConfig,
):
    owner_id = user.id

    # Avoid holding the authentication transaction
    # open while calling the embedding provider.
    db.rollback()

    reserve_ai_request(
        db=db,
        user=user,
        config=config,
    )

    with measure_ai_operation("job_search_embedding"):
        vector = generate_vector(payload.query)

    return search_jobs_by_vector(
        db=db,
        vector=vector,
        owner_id=owner_id,
        limit=payload.limit,
    )


@router.get(
    "/resumes/{resume_id}/jobs",
    response_model=list[JobSearchResult],
)
def recommend_jobs(
    resume_id: UUID,
    db: DBSession,
    user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
):
    resume = get_owned(
        db,
        Resume,
        resume_id,
        user,
    )

    if resume.embedding is None or resume.embedding_version != EMBEDDING_VERSION:
        raise HTTPException(
            status_code=409,
            detail="Generate the resume embedding first.",
        )

    return search_jobs_by_vector(
        db=db,
        query_embedding=resume.embedding,
        owner_id=user.id,
        limit=limit,
    )

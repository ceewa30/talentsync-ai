import logging
from copy import deepcopy
from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    HTTPException,
    Query,
    Response,
    status,
)
from langchain_core.exceptions import OutputParserException
from openai import OpenAIError
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.models.job import Job
from app.schemas.job import JobCreate, JobResponse
from app.security.dependencies import (
    CurrentUser,
    DBSession,
    SecurityConfig,
)
from app.security.metrics import measure_ai_operation
from app.security.ownership import get_owned, owned_query
from app.security.usage import reserve_ai_request
from app.services.ai_job_service import parse_job_with_ai

router = APIRouter()
logger = logging.getLogger(__name__)


# Create a job description
@router.post(
    "/",
    response_model=JobResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_job(
    payload: JobCreate,
    db: DBSession,
    user: CurrentUser,
):
    try:
        job = Job(
            **payload.model_dump(),
            parsed_data={},
            owner_id=user.id,
        )

        db.add(job)
        db.commit()
        db.refresh(job)

        return job

    except SQLAlchemyError as exc:
        db.rollback()

        logger.error("Failed to create job.")

        raise HTTPException(
            status_code=500,
            detail="Failed to create job.",
        ) from exc


# Retrieve owned jobs with pagination
@router.get(
    "/",
    response_model=list[JobResponse],
)
def list_jobs(
    db: DBSession,
    user: CurrentUser,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    statement = (
        owned_query(Job, user)
        .order_by(
            Job.created_at.desc(),
            Job.id.desc(),
        )
        .offset(skip)
        .limit(limit)
    )

    return db.scalars(statement).all()


# Retrieve a single owned job
@router.get(
    "/{job_id}",
    response_model=JobResponse,
)
def get_job(
    job_id: UUID,
    db: DBSession,
    user: CurrentUser,
):
    return get_owned(
        db,
        Job,
        job_id,
        user,
    )


# Extract job requirements using AI
@router.post(
    "/{job_id}/parse",
    response_model=JobResponse,
)
def parse_job(
    job_id: UUID,
    db: DBSession,
    user: CurrentUser,
    config: SecurityConfig,
):
    # Step 1: Verify ownership.
    owner_id = user.id

    job = get_owned(
        db,
        Job,
        job_id,
        user,
    )

    description = job.description
    title = job.title
    company = job.company
    location = job.location

    parsed_snapshot = deepcopy(job.parsed_data)

    # Step 2: Validate input.
    if not description or not description.strip():
        raise HTTPException(
            status_code=400,
            detail="Job description cannot be empty.",
        )

    # Step 3: Release the read transaction before AI call.
    db.rollback()

    # Step 4: Reserve one paid AI operation.
    reserve_ai_request(
        db=db,
        user_id=owner_id,
        config=config,
    )

    # Step 5: Extract job requirements using OpenAI.
    try:
        with measure_ai_operation("job_parse"):
            parsed_job = parse_job_with_ai(
                job_description=description,
                title=title,
                company=company,
                location=location,
            )

    except OpenAIError as exc:
        logger.error("AI job parsing request failed.")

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
            detail="AI returned invalid job data.",
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail="AI service is unavailable.",
        ) from exc

    # Step 6: Recheck ownership and lock the job.
    try:
        statement = (
            select(Job)
            .where(
                Job.id == job_id,
                Job.owner_id == owner_id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        job = db.scalar(statement)

        if job is None:
            raise HTTPException(
                status_code=404,
                detail="Job not found.",
            )

        # Prevent overwriting changes made during the AI call.
        if (
            job.description != description
            or job.title != title
            or job.company != company
            or job.location != location
            or job.parsed_data != parsed_snapshot
        ):
            raise HTTPException(
                status_code=409,
                detail="Job changed. Parse the job again.",
            )

        job.parsed_data = parsed_job.model_dump(mode="json")

        # Invalidate outdated embeddings.
        job.embedding = None
        job.embedding_version = None

        db.commit()
        db.refresh(job)

        return job

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError as exc:
        db.rollback()

        logger.error("Failed to save parsed job.")

        raise HTTPException(
            status_code=500,
            detail="Failed to save parsed job.",
        ) from exc


# Delete an owned job
@router.delete(
    "/{job_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_job(
    job_id: UUID,
    db: DBSession,
    user: CurrentUser,
):
    job = get_owned(
        db,
        Job,
        job_id,
        user,
    )

    try:
        db.delete(job)
        db.commit()

        return Response(
            status_code=status.HTTP_204_NO_CONTENT,
        )

    except SQLAlchemyError as exc:
        db.rollback()

        logger.error("Failed to delete job.")

        raise HTTPException(
            status_code=500,
            detail="Failed to delete job.",
        ) from exc

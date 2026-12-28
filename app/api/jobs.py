import logging
from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    HTTPException,
    Query,
    status,
)
from langchain_core.exceptions import OutputParserException
from openai import OpenAIError
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.models.job import Job
from app.schemas.job import JobCreate, JobResponse
from app.security.dependencies import CurrentUser, DBSession
from app.security.ownership import get_owned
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
        )

        job.owner_id = user.id

        db.add(job)
        db.commit()
        db.refresh(job)

        return job

    except SQLAlchemyError:
        db.rollback()

        logger.error("Failed to create job.")

        raise HTTPException(
            status_code=500,
            detail="Failed to create job.",
        )


# Retrieve all jobs with pagination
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
        select(Job, user)
        .order_by(Job.created_at.desc(), Job.id.desc())
        .offset(skip)
        .limit(limit)
    )

    return db.scalars(statement).all()


# Retrieve a single job
@router.get(
    "/{job_id}",
    response_model=JobResponse,
)
def get_job(
    job_id: UUID,
    db: DBSession,
    user: CurrentUser,
):
    # job = db.get(Job, job_id)

    # if job is None:
    #     raise HTTPException(
    #         status_code=404,
    #         detail="Job not found.",
    #     )

    # return job
    return get_owned(db, Job, job_id, user)


# Extract job requirements using AI
@router.post(
    "/{job_id}/parse",
    response_model=JobResponse,
)
def parse_job(
    job_id: UUID,
    db: DBSession,
):
    job = db.get(Job, job_id)

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Job not found.",
        )

    description = job.description
    title = job.title
    company = job.company
    location = job.location

    # Release the read transaction before AI call
    db.rollback()

    try:
        parsed_job = parse_job_with_ai(
            job_description=description,
            title=title,
            company=company,
            location=location,
        )

    except OpenAIError:
        logger.error("AI job parsing request failed.")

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
            detail="AI returned invalid job data.",
        )

    except RuntimeError:
        raise HTTPException(
            status_code=503,
            detail="AI service is unavailable.",
        )

    try:
        job = db.get(Job, job_id)

        if job is None:
            raise HTTPException(
                status_code=404,
                detail="Job not found.",
            )

        job.parsed_data = parsed_job.model_dump(mode="json")

        job.embedding = None
        job.embedding_version = None

        db.commit()
        db.refresh(job)

        return job

    except SQLAlchemyError:
        db.rollback()

        logger.error("Failed to save parsed job.")

        raise HTTPException(
            status_code=500,
            detail="Failed to save parsed job.",
        )


# Delete a job
@router.delete(
    "/{job_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_job(
    job_id: UUID,
    db: DBSession,
):
    job = db.get(Job, job_id)

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Job not found.",
        )

    try:
        db.delete(job)
        db.commit()

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Failed to delete job.",
        )

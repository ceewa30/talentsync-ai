import logging
from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)
from langchain_core.exceptions import OutputParserException
from openai import OpenAIError
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.job import Job
from app.models.match import Match
from app.models.resume import Resume
from app.schemas.match import (
    MatchCreate,
    MatchResponse,
)
from app.schemas.parsed_job import ParsedJob
from app.schemas.parsed_resume import ParsedResume
from app.services.ai_matching_service import (
    generate_match_recommendations,
)
from app.services.matching_service import (
    SCORING_VERSION,
    calculate_match,
)

router = APIRouter()
logger = logging.getLogger(__name__)


def serialize_match(match: Match) -> MatchResponse:
    return MatchResponse(
        id=match.id,
        resume_id=match.resume_id,
        job_id=match.job_id,
        match_score=match.match_score,
        scoring_version=match.scoring_version,
        match_details=match.match_details,
        recommendations=(match.recommendations or None),
        created_at=match.created_at,
    )


@router.post(
    "/",
    response_model=MatchResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_match(
    payload: MatchCreate,
    db: Annotated[Session, Depends(get_db)],
):

    resume = db.get(
        Resume,
        payload.resume_id,
    )

    if resume is None:
        raise HTTPException(
            status_code=404,
            detail="Resume not found.",
        )

    job = db.get(
        Job,
        payload.job_id,
    )

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Job not found.",
        )

    if not resume.parsed_data:
        raise HTTPException(
            status_code=409,
            detail="Resume must be parsed first.",
        )

    if not job.parsed_data:
        raise HTTPException(
            status_code=409,
            detail="Job must be parsed first.",
        )

    try:
        parsed_resume = ParsedResume.model_validate(resume.parsed_data)

        parsed_job = ParsedJob.model_validate(job.parsed_data)

    except ValidationError:
        raise HTTPException(
            status_code=409,
            detail=("Stored parsed data is invalid. Parse the resume and job again."),
        )

    # Release database transaction before AI call.
    db.rollback()

    try:
        score, details = calculate_match(
            parsed_resume,
            parsed_job,
        )

    except ValueError:
        raise HTTPException(
            status_code=409,
            detail="Invalid matching input data.",
        )

    recommendations = {}

    if payload.generate_recommendations:
        try:
            ai_result = generate_match_recommendations(
                resume=parsed_resume,
                job=parsed_job,
                match_score=score,
                match_details=details,
            )

            recommendations = ai_result.model_dump(mode="json")

        except (
            OpenAIError,
            OutputParserException,
            ValidationError,
            ValueError,
            TypeError,
            RuntimeError,
        ) as exc:
            # Preserve deterministic results even
            # when optional AI recommendations fail.
            logger.warning(
                "AI recommendations unavailable: %s",
                type(exc).__name__,
            )

    try:
        match = Match(
            resume_id=payload.resume_id,
            job_id=payload.job_id,
            match_score=score,
            scoring_version=SCORING_VERSION,
            match_details=details.model_dump(mode="json"),
            recommendations=recommendations,
        )

        db.add(match)
        db.commit()
        db.refresh(match)

        return serialize_match(match)

    except SQLAlchemyError:
        db.rollback()

        logger.error("Failed to save matching results.")

        raise HTTPException(
            status_code=500,
            detail="Failed to save matching results.",
        )


@router.get(
    "/{match_id}",
    response_model=MatchResponse,
)
def get_match(
    match_id: UUID,
    db: Annotated[Session, Depends(get_db)],
):
    match = db.get(Match, match_id)

    if match is None:
        raise HTTPException(
            status_code=404,
            detail="Match not found.",
        )

    return serialize_match(match)


@router.get(
    "/",
    response_model=list[MatchResponse],
)
def list_matches(
    db: Annotated[Session, Depends(get_db)],
    resume_id: UUID | None = None,
    job_id: UUID | None = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    statement = select(Match)

    if resume_id is not None:
        statement = statement.where(Match.resume_id == resume_id)

    if job_id is not None:
        statement = statement.where(Match.job_id == job_id)

    statement = (
        statement.order_by(
            Match.created_at.desc(),
            Match.id.desc(),
        )
        .offset(skip)
        .limit(limit)
    )

    matches = db.scalars(statement).all()

    return [serialize_match(match) for match in matches]


@router.delete(
    "/{match_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_match(
    match_id: UUID,
    db: Annotated[Session, Depends(get_db)],
):
    match = db.get(Match, match_id)

    if match is None:
        raise HTTPException(
            status_code=404,
            detail="Match not found.",
        )

    try:
        db.delete(match)
        db.commit()

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Failed to delete match.",
        )

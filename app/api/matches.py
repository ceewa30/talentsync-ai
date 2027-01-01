import logging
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
from sqlalchemy.exc import SQLAlchemyError

from app.models.job import Job
from app.models.match import Match
from app.models.resume import Resume
from app.models.user import User
from app.schemas.match import (
    MatchCreate,
    MatchResponse,
)
from app.schemas.parsed_job import ParsedJob
from app.schemas.parsed_resume import ParsedResume
from app.security.dependencies import (
    CurrentUser,
    DBSession,
    SecurityConfig,
)
from app.security.metrics import measure_ai_operation
from app.security.ownership import get_owned, owned_query
from app.security.usage import reserve_ai_request
from app.services.ai_matching_service import (
    generate_match_recommendations,
)
from app.services.matching_service import (
    SCORING_VERSION,
    calculate_match,
)

router = APIRouter()
logger = logging.getLogger(__name__)


def owned_match_query(user: User):
    return (
        owned_query(Match, user)
        .join(Resume, Match.resume_id == Resume.id)
        .join(Job, Match.job_id == Job.id)
        .where(
            Resume.owner_id == user.id,
            Job.owner_id == user.id,
        )
    )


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
    db: DBSession,
    user: CurrentUser,
    config: SecurityConfig,
):

    resume = get_owned(
        db=db,
        model=Resume,
        resource_id=payload.resume_id,
        user=user,
    )

    if resume is None:
        raise HTTPException(
            status_code=404,
            detail="Resume not found.",
        )

    job = get_owned(
        db=db,
        model=Job,
        resource_id=payload.job_id,
        user=user,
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
        reserve_ai_request(
            db=db,
            user=user,
            config=config,
        )
        try:
            with measure_ai_operation("match_recommendations"):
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

        match.owner_id = user.id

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
    db: DBSession,
    user: CurrentUser,
):
    statement = owned_match_query(user).where(Match.id == match_id)
    match = db.scalar(statement)

    if match is None:
        raise HTTPException(
            status_code=404,
            detail="Match not found.",
        )

    return match


@router.get(
    "/",
    response_model=list[MatchResponse],
)
def list_matches(
    db: DBSession,
    user: CurrentUser,
    resume_id: UUID | None = None,
    job_id: UUID | None = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    statement = owned_match_query(user)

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

    return db.scalars(statement).all()


@router.delete(
    "/{match_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_match(
    match_id: UUID,
    db: DBSession,
    user: CurrentUser,
):
    statement = owned_match_query(user).where(Match.id == match_id)

    match = db.scalar(statement)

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

    return Response(status_code=204)

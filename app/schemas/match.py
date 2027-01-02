from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MatchCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_id: UUID
    job_id: UUID
    generate_recommendations: bool = True


class MatchDetails(BaseModel):
    required_skill_score: float | None
    preferred_skill_score: float | None
    experience_score: float | None

    matched_required_skills: list[str]
    missing_required_skills: list[str]

    matched_preferred_skills: list[str]
    missing_preferred_skills: list[str]

    candidate_years_of_experience: float | None
    required_years_of_experience: float | None

    experience_status: str
    scoring_coverage: float = Field(ge=0, le=100)


class MatchRecommendations(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str
    strengths: list[str]
    skill_gaps: list[str]
    resume_improvements: list[str]
    learning_recommendations: list[str]
    interview_preparation: list[str]


class MatchResponse(BaseModel):
    id: UUID
    resume_id: UUID
    job_id: UUID

    match_score: float | None
    scoring_version: str

    match_details: MatchDetails
    recommendations: MatchRecommendations | None = None

    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @field_validator("recommendations", mode="before")
    @classmethod
    def normalize_recommendations(cls, value):
        if value == {}:
            return None

        return value

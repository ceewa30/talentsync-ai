from pydantic import BaseModel, ConfigDict, Field


class ParsedJob(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_title: str | None
    company: str | None
    location: str | None

    employment_type: str | None
    work_mode: str | None
    seniority_level: str | None

    job_summary: str | None

    required_skills: list[str]
    preferred_skills: list[str]
    soft_skills: list[str]

    minimum_years_of_experience: float | None = Field(
        description="Explicit minimum overall experience"
    )

    maximum_years_of_experience: float | None = Field(
        description="Explicit maximum overall experience"
    )

    responsibilities: list[str]

    education_requirements: list[str]
    certifications: list[str]

    industry: str | None

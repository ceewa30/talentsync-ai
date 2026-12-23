from pydantic import BaseModel, ConfigDict, Field


class StructureModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class WorkExperience(StructureModel):
    company: str | None
    job_title: str | None
    start_date: str | None
    end_date: str | None
    responsibilities: list[str]


class Education(StructureModel):
    institution: str | None
    degree: str | None
    field_of_study: str | None
    graduation_year: str | None


class ParsedResume(StructureModel):
    full_name: str | None
    email: str | None
    phone: str | None
    location: str | None
    professional_summary: str | None

    years_of_experience: float | None = Field(
        description="Total experience if reliably determinable"
    )

    technical_skills: list[str]
    soft_skills: list[str]
    work_experience: list[WorkExperience]
    education: list[Education]
    certifications: list[str]
    projects: list[str]
    languages: list[str]

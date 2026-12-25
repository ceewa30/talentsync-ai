import json
from math import isfinite

from app.ai.embeddings import (
    EMBEDDING_DIMENSIONS,
    get_embedding_client,
)
from app.schemas.parsed_job import ParsedJob
from app.schemas.parsed_resume import ParsedResume


def build_resume_text(resume: ParsedResume) -> str:
    data = {
        "technical_skills": resume.technical_skills,
        "job_titles": [
            item.job_title for item in resume.work_experience if item.job_title
        ],
        "years_of_experience": resume.years_of_experience,
    }

    if not data["technical_skills"] and not data["job_titles"]:
        raise ValueError("Resume has insufficient professional information.")

    return json.dumps(data, ensure_ascii=False, sort_keys=True)


def build_job_text(job: ParsedJob) -> str:
    data = {
        "job_title": job.job_title,
        "job_summary": job.job_summary,
        "required_skills": job.required_skills,
        "preferred_skills": job.preferred_skills,
        "responsibilities": job.responsibilities,
        "minimum_years_of_experience": (job.minimum_years_of_experience),
    }

    if not any(data.values()):
        raise ValueError("Job has insufficient information.")

    return json.dumps(data, ensure_ascii=False, sort_keys=True)


def embed_text(text: str) -> list[float]:
    if not text.strip():
        raise ValueError("Embedding text cannot be empty.")

    client = get_embedding_client()

    vector = client.embed_query(text)

    if len(vector) != EMBEDDING_DIMENSIONS:
        raise ValueError("Invalid embedding dimensions.")

    if not all(isfinite(value) for value in vector):
        raise ValueError("Embedding contains invalid values.")

    if not any(value != 0 for value in vector):
        raise ValueError("Embedding cannot be a zero vector.")

    return vector

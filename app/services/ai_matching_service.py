import json

from app.ai.llm import get_llm
from app.ai.prompts import MATCH_RECOMMENDATION_PROMPT
from app.schemas.match import (
    MatchDetails,
    MatchRecommendations,
)
from app.schemas.parsed_job import ParsedJob
from app.schemas.parsed_resume import ParsedResume


def generate_match_recommendations(
    resume: ParsedResume,
    job: ParsedJob,
    match_score: float | None,
    match_details: MatchDetails,
) -> MatchRecommendations:

    llm = get_llm()

    structured_llm = llm.with_structured_output(
        MatchRecommendations,
        method="json_schema",
        strict=True,
    )

    chain = MATCH_RECOMMENDATION_PROMPT | structured_llm

    candidate_data = {
        "technical_skills": resume.technical_skills,
        "years_of_experience": (resume.years_of_experience),
    }

    job_data = {
        "job_title": job.job_title,
        "required_skills": job.required_skills,
        "preferred_skills": job.preferred_skills,
        "minimum_years_of_experience": (job.minimum_years_of_experience),
    }

    result_data = {
        "match_score": match_score,
        **match_details.model_dump(mode="json"),
    }

    result = chain.invoke(
        {
            "candidate_skills": json.dumps(candidate_data),
            "job_requirements": json.dumps(job_data),
            "match_results": json.dumps(result_data),
        }
    )

    if not isinstance(
        result,
        MatchRecommendations,
    ):
        raise TypeError("AI returned invalid recommendations.")

    return result

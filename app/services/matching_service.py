from math import isfinite

from app.schemas.match import MatchDetails
from app.schemas.parsed_job import ParsedJob
from app.schemas.parsed_resume import ParsedResume
from app.utils.skill_normalizer import (
    normalize_skill,
    normalize_skills,
)

SCORING_VERSION = "1.0"

REQUIRED_SKILLS_WEIGHT = 0.60
PREFERRED_SKILLS_WEIGHT = 0.20
EXPERIENCE_WEIGHT = 0.20


def unique_skills(
    skills: list[str],
) -> dict[str, str]:
    """
    Deduplicate normalized skills while preserving
    the original display names.
    """
    result = {}

    for skill in skills:
        normalized = normalize_skill(skill)

        if normalized:
            result.setdefault(
                normalized,
                skill.strip(),
            )

    return result


def compare_skills(
    candidate_skills: set[str],
    job_skills: dict[str, str],
) -> tuple[list[str], list[str], float | None]:

    matched = []
    missing = []

    for normalized, original in job_skills.items():
        if normalized in candidate_skills:
            matched.append(original)
        else:
            missing.append(original)

    if not job_skills:
        return matched, missing, None

    score = len(matched) / len(job_skills) * 100

    return matched, missing, score


def calculate_experience_score(
    candidate_years: float | None,
    required_years: float | None,
) -> tuple[float | None, str]:

    if required_years is None or required_years == 0:
        return None, "not_required"

    if not isfinite(required_years) or required_years < 0:
        raise ValueError("Invalid required experience.")

    if candidate_years is None:
        return None, "unknown"

    if not isfinite(candidate_years) or candidate_years < 0:
        raise ValueError("Invalid candidate experience.")

    score = (
        min(
            candidate_years / required_years,
            1.0,
        )
        * 100
    )

    status = (
        "meets_requirement"
        if candidate_years >= required_years
        else "below_requirement"
    )

    return score, status


def calculate_match(
    resume: ParsedResume,
    job: ParsedJob,
) -> tuple[float | None, MatchDetails]:

    candidate_skills = normalize_skills(resume.technical_skills)

    required_skills = unique_skills(job.required_skills)

    preferred_skills = unique_skills(job.preferred_skills)

    # Avoid counting a skill twice when it appears
    # in both required and preferred categories.
    preferred_skills = {
        key: value
        for key, value in preferred_skills.items()
        if key not in required_skills
    }

    (
        matched_required,
        missing_required,
        required_score,
    ) = compare_skills(
        candidate_skills,
        required_skills,
    )

    (
        matched_preferred,
        missing_preferred,
        preferred_score,
    ) = compare_skills(
        candidate_skills,
        preferred_skills,
    )

    experience_score, experience_status = calculate_experience_score(
        resume.years_of_experience,
        job.minimum_years_of_experience,
    )

    components = [
        (
            required_score,
            REQUIRED_SKILLS_WEIGHT,
            bool(required_skills),
        ),
        (
            preferred_score,
            PREFERRED_SKILLS_WEIGHT,
            bool(preferred_skills),
        ),
        (
            experience_score,
            EXPERIENCE_WEIGHT,
            experience_status != "not_required",
        ),
    ]

    weighted_score = 0.0
    evaluated_weight = 0.0
    applicable_weight = 0.0

    for score, weight, applicable in components:
        if applicable:
            applicable_weight += weight

        if score is not None:
            weighted_score += score * weight
            evaluated_weight += weight

    overall_score = (
        round(weighted_score / evaluated_weight, 2) if evaluated_weight > 0 else None
    )

    coverage = (
        round(
            evaluated_weight / applicable_weight * 100,
            2,
        )
        if applicable_weight > 0
        else 0.0
    )

    details = MatchDetails(
        required_skill_score=(
            round(required_score, 2) if required_score is not None else None
        ),
        preferred_skill_score=(
            round(preferred_score, 2) if preferred_score is not None else None
        ),
        experience_score=(
            round(experience_score, 2) if experience_score is not None else None
        ),
        matched_required_skills=matched_required,
        missing_required_skills=missing_required,
        matched_preferred_skills=matched_preferred,
        missing_preferred_skills=missing_preferred,
        candidate_years_of_experience=(resume.years_of_experience),
        required_years_of_experience=(job.minimum_years_of_experience),
        experience_status=experience_status,
        scoring_coverage=coverage,
    )

    return overall_score, details

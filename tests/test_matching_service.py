import pytest

from app.schemas.parsed_job import ParsedJob
from app.schemas.parsed_resume import ParsedResume
from app.services.matching_service import (
    calculate_experience_score,
    calculate_match,
)


def make_resume(
    skills,
    years=5,
):
    return ParsedResume(
        full_name="John Smith",
        email=None,
        phone=None,
        location=None,
        professional_summary=None,
        years_of_experience=years,
        technical_skills=skills,
        soft_skills=[],
        work_experience=[],
        education=[],
        certifications=[],
        projects=[],
        languages=[],
    )


def make_job(
    required,
    preferred=None,
    years=5,
):
    return ParsedJob(
        job_title="Python Developer",
        company="TechNova AI",
        location=None,
        employment_type=None,
        work_mode=None,
        seniority_level=None,
        job_summary=None,
        required_skills=required,
        preferred_skills=preferred or [],
        soft_skills=[],
        minimum_years_of_experience=years,
        maximum_years_of_experience=None,
        responsibilities=[],
        education_requirements=[],
        certifications=[],
        industry=None,
    )


def test_perfect_match():
    resume = make_resume(["Python", "FastAPI", "Docker"])

    job = make_job(
        ["Python", "FastAPI"],
        ["Docker"],
    )

    score, details = calculate_match(resume, job)

    assert score == 100.0
    assert details.missing_required_skills == []
    assert details.scoring_coverage == 100.0


def test_partial_match():
    resume = make_resume(
        ["Python", "Docker"],
        years=3,
    )

    job = make_job(
        ["Python", "FastAPI"],
        ["Docker"],
        years=5,
    )

    score, details = calculate_match(resume, job)

    assert score == pytest.approx(62.0)
    assert details.missing_required_skills == ["FastAPI"]


def test_skill_alias_matching():
    resume = make_resume(["Postgres", "K8s"])

    job = make_job(["PostgreSQL", "Kubernetes"])

    score, details = calculate_match(resume, job)

    assert score == 100.0
    assert details.missing_required_skills == []


def test_no_preferred_skills():
    resume = make_resume(["Python"])

    job = make_job(
        ["Python"],
        preferred=[],
    )

    score, details = calculate_match(resume, job)

    assert score == 100.0
    assert details.preferred_skill_score is None


def test_missing_experience():
    resume = make_resume(
        ["Python"],
        years=None,
    )

    job = make_job(
        ["Python"],
        years=5,
    )

    score, details = calculate_match(resume, job)

    assert score == 100.0
    assert details.experience_score is None
    assert details.experience_status == "unknown"
    assert details.scoring_coverage == 75.0


def test_no_matching_skills():
    resume = make_resume(
        ["Java"],
        years=0,
    )

    job = make_job(
        ["Python", "FastAPI"],
        ["Docker"],
        years=5,
    )

    score, details = calculate_match(resume, job)

    assert score == 0.0
    assert details.matched_required_skills == []


def test_duplicate_skills():
    resume = make_resume(["Python"])

    job = make_job(
        ["Python", "PYTHON", "FastAPI"],
        years=None,
    )

    score, details = calculate_match(resume, job)

    assert score == 50.0
    assert details.matched_required_skills == ["Python"]


def test_no_job_requirements():
    resume = make_resume(["Python"])

    job = make_job(
        required=[],
        preferred=[],
        years=None,
    )

    score, details = calculate_match(resume, job)

    assert score is None
    assert details.scoring_coverage == 0.0


def test_overlapping_required_preferred_skills():
    resume = make_resume(["Python"])

    job = make_job(
        required=["Python"],
        preferred=["PYTHON", "Docker"],
        years=None,
    )

    score, details = calculate_match(resume, job)

    assert score == 75.0
    assert details.missing_preferred_skills == ["Docker"]


def test_experience_score_capped_at_100():
    score, status = calculate_experience_score(
        candidate_years=10,
        required_years=5,
    )

    assert score == 100.0
    assert status == "meets_requirement"


def test_negative_experience():
    with pytest.raises(ValueError):
        calculate_experience_score(
            candidate_years=-1,
            required_years=5,
        )

from unittest.mock import MagicMock, patch

import pytest

from app.schemas.parsed_job import ParsedJob
from app.services.ai_job_service import parse_job_with_ai


def test_empty_job_description():
    with pytest.raises(
        ValueError,
        match="Job description cannot be empty",
    ):
        parse_job_with_ai("")


def test_parse_job_with_ai():
    expected = ParsedJob(
        job_title="Python Developer",
        company="TechNova AI",
        location=None,
        employment_type="Full-time",
        work_mode=None,
        seniority_level=None,
        job_summary="Develop backend applications.",
        required_skills=["Python", "FastAPI"],
        preferred_skills=["Docker"],
        soft_skills=[],
        minimum_years_of_experience=3,
        maximum_years_of_experience=None,
        responsibilities=[],
        education_requirements=[],
        certifications=[],
        industry=None,
    )

    mock_chain = MagicMock()
    mock_chain.invoke.return_value = expected

    with (
        patch("app.services.ai_job_service.get_llm"),
        patch("app.services.ai_job_service.JOB_PARSING_PROMPT") as mock_prompt,
    ):
        mock_prompt.__or__.return_value = mock_chain

        result = parse_job_with_ai(
            job_description=(
                "Python and FastAPI required. "
                "Docker preferred. Minimum 3 years "
                "of experience. Full-time position."
            ),
            title="Python Developer",
            company="TechNova AI",
        )

        assert result.job_title == "Python Developer"
        assert "Python" in result.required_skills
        assert "Docker" in result.preferred_skills
        assert result.minimum_years_of_experience == 3

        mock_chain.invoke.assert_called_once_with(
            {
                "title": "Python Developer",
                "company": "TechNova AI",
                "location": "",
                "job_description": (
                    "Python and FastAPI required. "
                    "Docker preferred. Minimum 3 years "
                    "of experience. Full-time position."
                ),
            }
        )


def test_invalid_ai_response():
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = {"job_title": "Python Developer"}

    with (
        patch("app.services.ai_job_service.get_llm"),
        patch("app.services.ai_job_service.JOB_PARSING_PROMPT") as mock_prompt,
    ):
        mock_prompt.__or__.return_value = mock_chain

        with pytest.raises(
            ValueError,
            match="AI did not return valid job requirements",
        ):
            parse_job_with_ai("Python developer with FastAPI experience.")

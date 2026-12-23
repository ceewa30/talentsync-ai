
from unittest.mock import MagicMock, patch

import pytest

from app.schemas.parsed_resume import ParsedResume
from app.services.ai_resume_service import (
    parse_resume_with_ai,
)


def test_empty_resume():
    with pytest.raises(
        ValueError,
        match="Resume text cannot be empty",
    ):
        parse_resume_with_ai("")


def test_parse_resume_with_ai():
    expected = ParsedResume(
        full_name="John Smith",
        email=None,
        phone=None,
        location=None,
        professional_summary=None,
        years_of_experience=None,
        technical_skills=["Python", "FastAPI"],
        soft_skills=[],
        work_experience=[],
        education=[],
        certifications=[],
        projects=[],
        languages=[],
    )

    mock_chain = MagicMock()
    mock_chain.invoke.return_value = expected

    with (
        patch(
            "app.services.ai_resume_service.get_llm"
        ),
        patch(
            "app.services.ai_resume_service.RESUME_PARSING_PROMPT"
        ) as mock_prompt,
    ):
        mock_prompt.__or__.return_value = mock_chain

        result = parse_resume_with_ai(
            "John Smith, Python and FastAPI developer."
        )

        assert result.full_name == "John Smith"
        assert "Python" in result.technical_skills

        mock_chain.invoke.assert_called_once_with(
            {
                "resume_text":
                    "John Smith, Python and FastAPI developer."
            }
        )

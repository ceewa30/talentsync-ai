import pytest
from pydantic import ValidationError

from app.schemas.match import MatchRecommendations, MatchResponse


@pytest.mark.parametrize("value", [{}, None])
def test_empty_recommendations(value):
    assert MatchResponse.normalize_recommendations(value) is None


def test_preserve_valid_recommendations():
    recommendations = {
        "summary": "Strong backend development experience.",
        "strengths": ["Python", "FastAPI"],
        "skill_gaps": ["Kubernetes"],
        "resume_improvements": ["Highlight API development"],
        "learning_recommendations": ["Learn Kubernetes"],
        "interview_preparation": ["Review system design"],
    }

    normalized = MatchResponse.normalize_recommendations(recommendations)

    result = MatchRecommendations.model_validate(normalized)

    assert result.summary == recommendations["summary"]
    assert result.strengths == ["Python", "FastAPI"]


def test_incomplete_recommendations_rejected():
    normalized = MatchResponse.normalize_recommendations(
        {"summary": "Incomplete recommendations"}
    )

    with pytest.raises(ValidationError):
        MatchRecommendations.model_validate(normalized)

import pytest

from app.utils.skill_normalizer import (
    normalize_skill,
    normalize_skills,
)


@pytest.mark.parametrize(
    "original, expected",
    [
        ("Python", "python"),
        ("  PYTHON  ", "python"),
        ("Postgres", "postgresql"),
        ("K8s", "kubernetes"),
        ("JS", "javascript"),
        ("REST APIs", "rest api"),
        ("Amazon Web Services", "aws"),
        ("Fast API", "fastapi"),
        ("Py Test", "pytest"),
    ],
)
def test_normalize_skill(original, expected):
    assert normalize_skill(original) == expected


def test_normalize_duplicate_skills():
    skills = [
        "Python",
        "PYTHON",
        "Postgres",
        "PostgreSQL",
    ]

    assert normalize_skills(skills) == {
        "python",
        "postgresql",
    }


def test_empty_skills():
    assert normalize_skills(["", " "]) == set()


def test_different_skills_not_equivalent():
    assert normalize_skill("Java") != normalize_skill("JavaScript")

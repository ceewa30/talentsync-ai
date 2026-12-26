from pathlib import Path

from pytest import MonkeyPatch

from app.core.config import Settings


def test_default_settings(monkeypatch: MonkeyPatch) -> None:
    """Ensure environment variables don't interfere with default checks."""

    for variable in (
        "APP_NAME",
        "APP_ENV",
        "DEBUG",
        "OPENAI_API_KEY",
        "OPENAI_MODEL",
        "DATABASE_URL",
    ):
        monkeypatch.delenv(variable, raising=False)

    config = Settings(_env_file=None)

    assert config.APP_NAME == "TalentSync AI"
    assert config.APP_ENV == "development"
    assert config.DEBUG is True
    assert config.OPENAI_API_KEY == ""
    assert config.OPENAI_MODEL == "gpt-5.4-mini"
    assert (
        config.DATABASE_URL
        == "postgresql+psycopg://talentsync_user:talentsync_pass@localhost:5432/talentsync_db"
    )


def test_environment_override(monkeypatch: MonkeyPatch) -> None:
    """Verify that environment variables override defaults."""
    monkeypatch.setenv("APP_ENV", "test")

    config = Settings(_env_file=None)

    assert config.APP_ENV == "test"


def test_env_variable_overrides(monkeypatch: MonkeyPatch) -> None:
    """Verify multiple environment variable overrides."""

    monkeypatch.setenv("APP_NAME", "RoleFit AI")
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DEBUG", "false")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-12345")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-4.1-mini")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://user:pass@db:5432/prod",
    )

    config = Settings(_env_file=None)

    assert config.APP_NAME == "RoleFit AI"
    assert config.APP_ENV == "production"
    assert config.DEBUG is False
    assert config.OPENAI_API_KEY == "sk-test-12345"
    assert config.OPENAI_MODEL == "gpt-4.1-mini"
    assert config.DATABASE_URL == "postgresql+psycopg://user:pass@db:5432/prod"


def test_env_file_loading(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    """Verify settings are loaded from a temporary dotenv file."""

    monkeypatch.delenv("APP_NAME", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    env_file = tmp_path / ".env"

    env_file.write_text(
        'APP_NAME="TalentSync Staging"\n'
        'OPENAI_API_KEY="sk-from-dotenv"\n'
        'UNRELATED_VAR="should_be_ignored"\n',
        encoding="utf-8",
    )

    config = Settings(_env_file=env_file)

    assert config.APP_NAME == "TalentSync Staging"
    assert config.OPENAI_API_KEY == "sk-from-dotenv"
    assert not hasattr(config, "UNRELATED_VAR")

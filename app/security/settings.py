from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class SecuritySettings(BaseSettings):
    """Keep security settings separate from existing application defaults."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    JWT_SECRET: SecretStr = Field(min_length=32)
    JWT_ISSUER: str = "talentsync-ai"
    JWT_AUDIENCE: str = "talentsync-api"
    ACCESS_TOKEN_MINUTES: int = Field(default=15, ge=1, le=60)
    ALLOW_SIGNUP: bool = False
    AI_DAILY_REQUEST_LIMIT: int = Field(default=20, ge=1, le=1000)

    @field_validator("JWT_SECRET")
    @classmethod
    def reject_placeholder(cls, value: SecretStr) -> SecretStr:
        if value.get_secret_value().startswith("REPLACE_WITH"):
            raise ValueError("Generate a unique JWT signing secret.")
        return value


def get_security_settings() -> SecuritySettings:
    return SecuritySettings()

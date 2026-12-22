from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "TalentSync AI"
    APP_ENV: str = "development"
    DEBUG: bool = True

    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4.1-mini"

    DATABASE_URL: str = (
        "postgresql+psycopg://postgres:password"
        "@localhost:5432/smartmatch_db"
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
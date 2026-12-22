from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent

class Settings(BaseSettings):
    APP_NAME: str = "TalentSync AI"
    APP_ENV: str = "development"
    DEBUG: bool = True

    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4.1-mini"

    DATABASE_URL: str = (
        "postgresql+psycopg://talentsync_user:talentsync_pass@localhost:5432/talentsync_db"
    )

    model_config = SettingsConfigDict(
        env_file= BASE_DIR /".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

if __name__ == "__main__":
    print(BASE_DIR)
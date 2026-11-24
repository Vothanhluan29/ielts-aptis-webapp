from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "IELTS & Aptis Preparation Platform"
    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    # Optional: the API still starts without Gemini; AI features report unavailable.
    GEMINI_API_KEY: str = ""
    GOOGLE_CLIENT_ID: str

    ENVIRONMENT: str = "development"
    BASE_URL: str = "http://localhost:8000"
    MEDIA_ROOT: Path = Path(__file__).resolve().parents[2] / "static"
    MEDIA_UPLOAD_CONCURRENCY: int = Field(default=4, ge=1, le=32)
    UPLOAD_IDLE_TIMEOUT_SECONDS: float = Field(default=60, gt=0)
    UPLOAD_BODY_TIMEOUT_SECONDS: float = Field(default=600, gt=0)
    LOG_LEVEL: str = "INFO"
    SPEAKING_GRADING_CONCURRENCY: int = Field(default=2, ge=1, le=8)
    SPEAKING_GRADING_TIMEOUT_SECONDS: float = Field(default=1200, gt=0)

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() == "production" or self.BASE_URL.startswith("https://")

    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()

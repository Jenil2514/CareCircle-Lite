from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    app_name: str = "CareCircle Lite API"
    database_url: str = (
        "postgresql+asyncpg://careuser:carepassword@localhost:5432/carecircle"
    )
    gemini_api_key: str = ""
    groq_api_key: str = ""
    openai_api_key: str = ""
    jwt_secret_key: str = "dev-insecure-change-me-carecircle-jwt-secret-key"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7  # 7 days
    cors_origins: list[str] = ["*"]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "SAGE AI Platform"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"
    DEBUG: bool = False

    # Comma-separated browser origins allowed to call this API.
    FRONTEND_ORIGINS: str = "http://localhost:3000,https://sage-ai-platform-aakor-okara-greatnames-projects.vercel.app,https://sage-ai-platform-git-main-aakor-okara-greatnames-projects.vercel.app"

    # DATABASE_URL is reserved for Alembic/migration administration.
    # FastAPI must use the separately provisioned least-privilege role.
    DATABASE_URL: str | None = None
    SAGE_APP_DATABASE_URL: str | None = None

    SUPABASE_URL: str | None = None
    GEMINI_API_KEY: str | None = None
    # Keep stable across deployments; minimum 32 characters.
    SAGE_ID_QR_SECRET: str | None = None

    # Internal prepaid attendance SMS dispatcher; keep the secret stable and private.
    SAGE_SMS_DISPATCH_SECRET: str | None = None
    SAGE_LEARNER_REMINDER_SECRET: str | None = None
    # Selected transactional SMS gateway for Nigerian school notifications.
    SMS_PROVIDER: str = "africas_talking"
    PAYSTACK_SECRET_KEY: str | None = None
    AFRICASTALKING_USERNAME: str | None = None
    AFRICASTALKING_API_KEY: str | None = None
    AFRICASTALKING_SENDER_ID: str | None = None
    AFRICASTALKING_BASE_URL: str = "https://api.africastalking.com/version1/messaging"
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()

import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    # Allow shared env files (e.g. POSTGRES_PASSWORD for the db service)
    # to carry variables the backend does not define.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    # Database
    database_url: str = os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://postgres:postgres@localhost:5432/carduitive"
    )
    
    # Security
    secret_key: str = os.getenv("SECRET_KEY", "your-secret-key-change-this-in-production")
    
    # Google OAuth
    google_client_id: str = os.getenv("GOOGLE_CLIENT_ID", "")
    google_client_secret: str = os.getenv("GOOGLE_CLIENT_SECRET", "")
    
    # Frontend URL (for redirects)
    frontend_url: str = os.getenv("FRONTEND_URL", "http://localhost:5173")
    
    # Environment
    environment: str = os.getenv("ENVIRONMENT", "development")


@lru_cache()
def get_settings() -> Settings:
    return Settings()

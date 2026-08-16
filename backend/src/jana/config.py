from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="JANA_",
        extra="ignore",
    )

    app_name: str = "Jana"
    database_url: str = "sqlite:///./data/jana.db"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.6-flash"
    session_hours: int = 168
    cookie_secure: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()

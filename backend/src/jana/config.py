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
    # Padrão de desenvolvimento: o modelo mais rápido que cumpre o contrato de
    # ações. Medido em 17/08/2026 — 15/15 contratos em três rodadas, ~2 s por
    # turno, contra ~6,4 s do `gemini-3.6-flash`. Raciocínio mais forte só será
    # necessário onde a medição mostrar que faz falta.
    gemini_model: str = "gemini-3.1-flash-lite"
    gemini_stt_model: str = "gemini-3.1-flash-lite"
    gemini_tts_model: str = "gemini-3.1-flash-tts-preview"
    gemini_tts_voice: str = "Kore"
    google_cloud_project: str | None = None
    google_stt_model: str = "chirp_3"
    session_hours: int = 168
    cookie_secure: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()

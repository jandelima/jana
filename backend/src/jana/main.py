from fastapi import FastAPI

from jana.api import create_api_router
from jana.config import Settings, get_settings
from jana.database import (
    Base,
    create_database_engine,
    create_session_factory,
    migrate_legacy_schema,
    session_dependency,
)
from jana.interpreter import GeminiInterpreter, MissingApiKeyInterpreter
from jana.service import InteractionService
from jana.voice import (
    GeminiAudioTranscriber,
    GeminiSynthesizer,
    GoogleSpeechTranscriber,
    MissingSynthesizer,
    MissingTranscriber,
)
from jana.voice_session import create_voice_session_router


def create_app(
    settings: Settings | None = None,
    interpreter=None,
    transcriber=None,
    synthesizer=None,
) -> FastAPI:
    settings = settings or get_settings()
    engine = create_database_engine(settings)
    migrate_legacy_schema(engine)
    Base.metadata.create_all(engine)
    session_factory = create_session_factory(engine)
    get_session = session_dependency(session_factory)

    if interpreter is None:
        interpreter = (
            GeminiInterpreter(settings.gemini_api_key, settings.gemini_model)
            if settings.gemini_api_key
            else MissingApiKeyInterpreter()
        )
    if transcriber is None:
        transcriber = (
            GoogleSpeechTranscriber(settings.google_cloud_project, settings.google_stt_model)
            if settings.google_cloud_project
            else GeminiAudioTranscriber(settings.gemini_api_key, settings.gemini_stt_model)
            if settings.gemini_api_key
            else MissingTranscriber()
        )
    if synthesizer is None:
        synthesizer = (
            GeminiSynthesizer(
                settings.gemini_api_key, settings.gemini_tts_model, settings.gemini_tts_voice
            )
            if settings.gemini_api_key
            else MissingSynthesizer()
        )

    app = FastAPI(title=settings.app_name, version="0.1.0")
    app.state.engine = engine
    app.state.session_factory = session_factory
    interaction_service = InteractionService(interpreter)
    app.include_router(
        create_api_router(
            get_session,
            settings,
            interaction_service,
            transcriber,
            synthesizer,
        )
    )
    app.include_router(
        create_voice_session_router(
            session_factory,
            settings,
            interaction_service,
            transcriber,
            synthesizer,
        )
    )
    return app


app = create_app()

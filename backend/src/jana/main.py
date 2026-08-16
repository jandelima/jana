from fastapi import FastAPI

from jana.api import create_api_router
from jana.config import Settings, get_settings
from jana.database import Base, create_database_engine, create_session_factory, session_dependency
from jana.interpreter import GeminiInterpreter, MissingApiKeyInterpreter
from jana.service import InteractionService


def create_app(settings: Settings | None = None, interpreter=None) -> FastAPI:
    settings = settings or get_settings()
    engine = create_database_engine(settings)
    Base.metadata.create_all(engine)
    session_factory = create_session_factory(engine)
    get_session = session_dependency(session_factory)

    if interpreter is None:
        interpreter = (
            GeminiInterpreter(settings.gemini_api_key, settings.gemini_model)
            if settings.gemini_api_key
            else MissingApiKeyInterpreter()
        )

    app = FastAPI(title=settings.app_name, version="0.1.0")
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.include_router(create_api_router(get_session, settings, InteractionService(interpreter)))
    return app


app = create_app()

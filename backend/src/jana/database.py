from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from jana.config import Settings


class Base(DeclarativeBase):
    pass


def _ensure_sqlite_directory(database_url: str) -> None:
    prefix = "sqlite:///"
    if not database_url.startswith(prefix):
        return
    raw_path = database_url.removeprefix(prefix)
    if raw_path == ":memory:":
        return
    Path(raw_path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)


def create_database_engine(settings: Settings) -> Engine:
    _ensure_sqlite_directory(settings.database_url)
    connect_args = (
        {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
    )
    engine = create_engine(settings.database_url, connect_args=connect_args)

    if settings.database_url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:  # type: ignore[no-untyped-def]
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


def migrate_legacy_schema(engine: Engine) -> None:
    """Aplica somente evoluções aditivas necessárias ao protótipo local existente."""
    if engine.dialect.name != "sqlite" or "action_records" not in inspect(engine).get_table_names():
        return
    columns = {column["name"] for column in inspect(engine).get_columns("action_records")}
    additions = {
        "inverse_payload": "JSON",
        "confirmed_at": "DATETIME",
        "undone_at": "DATETIME",
    }
    with engine.begin() as connection:
        for name, data_type in additions.items():
            if name not in columns:
                connection.execute(
                    text(f"ALTER TABLE action_records ADD COLUMN {name} {data_type}")
                )


def session_dependency(factory: sessionmaker[Session]):
    def _get_session() -> Generator[Session, None, None]:
        with factory() as session:
            yield session

    return _get_session

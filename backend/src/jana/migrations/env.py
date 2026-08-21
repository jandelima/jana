"""Ambiente do Alembic.

Suporta dois modos de uso:

1. programático — a aplicação passa uma conexão viva em ``config.attributes``,
   que é como o startup local aplica as migrações sem depender de CWD nem de
   ``alembic.ini``;
2. linha de comando — a URL vem do ``alembic.ini`` ou de ``JANA_DATABASE_URL``,
   usado para gerar e revisar migrações durante o desenvolvimento.

``render_as_batch`` é obrigatório: o SQLite não implementa ``ALTER TABLE`` para
alterar ou remover colunas, e o modo batch do Alembic contorna isso recriando a
tabela e copiando os dados — o procedimento recomendado pela documentação.
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from jana.config import get_settings
from jana.database import Base
from jana.models import *  # noqa: F401,F403 - registra os modelos no metadata
from jana.sqltypes import UTCDateTime

config = context.config

if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _database_url() -> str:
    return config.get_main_option("sqlalchemy.url") or get_settings().database_url


def render_item(item_type, obj, autogen_context):
    """Renderiza tipos próprios como o tipo SQL equivalente.

    Sem isto, a autogeração escreveria ``jana.sqltypes.UTCDateTime`` dentro da
    revisão, acoplando a migração ao código da aplicação. Uma migração precisa
    continuar reproduzível mesmo depois que esse tipo mudar de nome ou de
    comportamento — e no nível do DDL ele é apenas um DATETIME com fuso.
    """
    if item_type == "type" and isinstance(obj, UTCDateTime):
        autogen_context.imports.add("import sqlalchemy as sa")
        return "sa.DateTime(timezone=True)"
    return False


def run_migrations_offline() -> None:
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
        compare_type=True,
        render_item=render_item,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = config.attributes.get("connection")
    if connectable is not None:
        _run(connectable)
        return

    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = _database_url()
    engine = engine_from_config(section, prefix="sqlalchemy.", poolclass=pool.NullPool)
    with engine.connect() as connection:
        _run(connection)
    engine.dispose()


def _run(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=True,
        compare_type=True,
        render_item=render_item,
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

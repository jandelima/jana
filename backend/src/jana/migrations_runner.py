"""Aplicação das migrações do Alembic.

A Jana é um programa local monousuário; exigir que o usuário rode um comando de
migração antes de abrir a aplicação seria fricção sem contrapartida. As migrações
sobem junto com o processo.

Isso pressupõe **um único processo escrevendo no banco**. Com mais de um, a
aplicação precisará migrar para um passo explícito de implantação. Durante o
desenvolvimento com `--reload`, vale lembrar que editar uma migração a aplica
imediatamente ao banco de trabalho.

Não há mais adoção de bancos legados. Ela existiu enquanto havia bancos criados
por `create_all`, antes do Alembic; em 17 de agosto de 2026 esses dados foram
descartados junto com o colapso das revisões, e manter o código de adoção seria
carregar compatibilidade com um estado que não existe mais.
"""

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy.engine import Connection, Engine

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def build_config(connection: Connection | None = None, url: str | None = None) -> Config:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    if url:
        # configparser interpola '%'; a URL precisa escapá-lo.
        config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    if connection is not None:
        config.attributes["connection"] = connection
    config.attributes["configure_logger"] = False
    return config


def current_revision(connection: Connection) -> str | None:
    return MigrationContext.configure(connection).get_current_revision()


def apply_migrations(engine: Engine) -> None:
    """Leva o banco até a revisão mais recente."""
    with engine.begin() as connection:
        command.upgrade(build_config(connection=connection, url=str(engine.url)), "head")

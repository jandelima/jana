"""Aplicação das migrações.

O histórico foi colapsado num baseline único em 17 de agosto de 2026, junto com
o descarte dos dados de teste. O que estes testes protegem não é mais a adoção de
bancos antigos, e sim duas propriedades que valem para sempre: a migração leva um
banco novo até a cabeça, e uma migração que falha não deixa rastro.
"""

import pytest
import sqlalchemy as sa
from sqlalchemy import create_engine

from jana.migrations_runner import apply_migrations, build_config, current_revision

LIFECYCLE_COLUMNS = {"inverse_payload", "confirmed_at", "undone_at"}


def _engine(tmp_path, name="jana.db"):
    return create_engine(f"sqlite:///{tmp_path / name}")


def _columns(engine, table):
    with engine.connect() as connection:
        return {column["name"] for column in sa.inspect(connection).get_columns(table)}


def _head(engine):
    from alembic.script import ScriptDirectory

    return ScriptDirectory.from_config(build_config(url=str(engine.url))).get_current_head()


def test_fresh_database_reaches_head(tmp_path):
    engine = _engine(tmp_path)
    apply_migrations(engine)

    with engine.connect() as connection:
        assert current_revision(connection) == _head(engine)
        tables = set(sa.inspect(connection).get_table_names())

    assert {"context_links", "calendar_event_overrides", "progress_entries"} <= tables
    assert LIFECYCLE_COLUMNS <= _columns(engine, "action_records")


def test_the_schema_matches_the_models(tmp_path):
    """O baseline foi gerado a partir dos modelos; ele precisa continuar batendo.

    Sem esta comparação, um modelo alterado sem migração correspondente passaria
    despercebido até quebrar em produção — que é exatamente o risco que a
    remoção do ``create_all`` pretendia eliminar.
    """
    from alembic.autogenerate import compare_metadata
    from alembic.runtime.migration import MigrationContext

    from jana.database import Base

    engine = _engine(tmp_path)
    apply_migrations(engine)

    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        difference = compare_metadata(context, Base.metadata)

    assert difference == [], f"schema e modelos divergiram: {difference}"


def test_applying_twice_is_a_no_op(tmp_path):
    engine = _engine(tmp_path)
    apply_migrations(engine)
    apply_migrations(engine)

    with engine.connect() as connection:
        assert current_revision(connection) == _head(engine)


def test_failed_ddl_rolls_back(tmp_path):
    """DDL no SQLite precisa ser transacional, ou uma migração falha pela metade.

    O `pysqlite` só abre transação antes de DML. Sem a correção em
    `create_database_engine`, o CREATE TABLE abaixo sobreviveria à exceção — foi
    assim que uma migração interrompida deixou dois bancos com a tabela criada e
    a versão do Alembic ainda na revisão anterior.
    """
    from jana.config import Settings
    from jana.database import create_database_engine

    engine = create_database_engine(Settings(database_url=f"sqlite:///{tmp_path / 'ddl.db'}"))

    with pytest.raises(RuntimeError, match="falha proposital"):
        with engine.begin() as connection:
            connection.execute(sa.text("CREATE TABLE meia_migracao (id TEXT PRIMARY KEY)"))
            raise RuntimeError("falha proposital no meio da migração")

    with engine.connect() as connection:
        assert "meia_migracao" not in sa.inspect(connection).get_table_names()

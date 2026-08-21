"""Fuso horário: a invariante imposta pela persistência.

O defeito original tinha duas metades. A persistência descartava o fuso, e as
colunas passaram a guardar bases diferentes sem marcação — UTC nos carimbos de
auditoria, hora local nas datas de agenda. A serialização então entregava ao
navegador uma data sem deslocamento, que o JavaScript interpreta como hora
local: foi assim que o Registro passou a exibir cada turno três horas adiantado.

Os dados afetados foram descartados junto com o colapso das migrações. O que
resta proteger é a invariante que impede o defeito de voltar.
"""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest
import sqlalchemy as sa
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from jana.migrations_runner import apply_migrations
from jana.models import CalendarEvent
from jana.schemas import InterpretationPlan
from jana.timeconv import parse_datetime

SAO_PAULO = ZoneInfo("America/Sao_Paulo")


def _migrated_engine(tmp_path, name="tz.db"):
    engine = create_engine(f"sqlite:///{tmp_path / name}")
    apply_migrations(engine)
    return engine


def test_civil_time_is_stored_as_the_correct_utc_instant(tmp_path):
    engine = _migrated_engine(tmp_path)
    with Session(engine) as session:
        session.add(
            CalendarEvent(
                id="e1",
                title="Reunião",
                starts_at=datetime(2026, 8, 18, 15, 0, tzinfo=SAO_PAULO),
                status="scheduled",
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )
        session.commit()

    # Na coluna, UTC inequívoco: 15h em São Paulo são 18h UTC.
    with engine.connect() as connection:
        raw = connection.execute(sa.text("SELECT starts_at FROM calendar_events")).scalar()
    assert str(raw).startswith("2026-08-18 18:00:00")

    # Na leitura, sempre consciente — nunca mais um datetime ingênuo solto.
    with Session(engine) as session:
        loaded = session.get(CalendarEvent, "e1")
        assert loaded.starts_at.tzinfo is not None
        assert loaded.starts_at == datetime(2026, 8, 18, 15, 0, tzinfo=SAO_PAULO)
        assert loaded.starts_at.astimezone(SAO_PAULO).hour == 15


def test_naive_datetime_is_rejected_instead_of_silently_corrupting(tmp_path):
    """A invariante é imposta pelo tipo, não pela disciplina de quem escreve o código."""
    engine = _migrated_engine(tmp_path)
    with Session(engine) as session:
        session.add(
            CalendarEvent(
                id="e2",
                title="Sem fuso",
                starts_at=datetime(2026, 8, 18, 15, 0),
                status="scheduled",
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )
        with pytest.raises(Exception, match="sem fuso"):
            session.commit()


def test_api_serializes_an_explicit_offset(authenticated_client):
    """Sem deslocamento no JSON, o navegador lê a data como hora local."""
    client = authenticated_client(InterpretationPlan(reply="Certo."))
    response = client.post("/api/interactions", json={"text": "oi", "modality": "text"})
    assert response.status_code == 200

    created = response.json()["created_at"]
    assert created.endswith("Z") or "+00:00" in created, created
    # E o instante precisa continuar sendo o mesmo, não deslocado.
    assert abs((parse_datetime(created) - datetime.now(UTC)).total_seconds()) < 120

"""Recorrência real: regra, expansão, exceções e honestidade da resposta.

O defeito corrigido aqui era o mais enganoso do incremento anterior. A Jana
gravava "toda segunda" como texto, **afirmava que o compromisso passara a ser
semanal**, e nenhuma ocorrência futura existia.
"""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from jana.recurrence import InvalidRecurrence, build_rrule, describe, expand, parse_phrase
from jana.schemas import InterpretationPlan, ProposedAction

SAO_PAULO = ZoneInfo("America/Sao_Paulo")
NEW_YORK = ZoneInfo("America/New_York")


# ── A regra ──────────────────────────────────────────────────────────────────

def test_structured_fields_become_a_valid_rrule():
    assert build_rrule("WEEKLY", byday="MO") == "FREQ=WEEKLY;BYDAY=MO"
    assert build_rrule("WEEKLY", interval=2, byday="MO,TH") == "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,TH"
    assert build_rrule("DAILY", count=5) == "FREQ=DAILY;COUNT=5"
    assert build_rrule(None) is None


@pytest.mark.parametrize(
    "kwargs",
    [
        {"freq": "SOMETIMES"},
        {"freq": "WEEKLY", "byday": "XX"},
        {"freq": "DAILY", "count": 5, "until": datetime(2027, 1, 1, tzinfo=UTC)},
        {"freq": "DAILY", "count": 99_999},
    ],
)
def test_invalid_rules_are_refused(kwargs):
    freq = kwargs.pop("freq")
    with pytest.raises(InvalidRecurrence):
        build_rrule(freq, **kwargs)


def test_common_brazilian_phrases_are_understood():
    assert parse_phrase("toda segunda") == "FREQ=WEEKLY;BYDAY=MO"
    assert parse_phrase("todo dia") == "FREQ=DAILY"
    assert parse_phrase("todas as quintas") == "FREQ=WEEKLY;BYDAY=TH"
    # E o que não for reconhecido devolve None — é esse None que vira pendência.
    assert parse_phrase("de vez em quando") is None


def test_description_is_derived_from_the_rule():
    assert describe("FREQ=WEEKLY;BYDAY=MO") == "toda segunda"
    assert describe("FREQ=DAILY") == "todo dia"
    assert describe("FREQ=WEEKLY;INTERVAL=2;BYDAY=TH") == "a cada 2 semanas (quinta)"
    assert describe("FREQ=DAILY;COUNT=3") == "todo dia, 3 vezes"
    assert describe(None) is None


# ── A expansão ───────────────────────────────────────────────────────────────

def _expand(rule, start, tz="America/Sao_Paulo", days=30, overrides=None):
    return expand(
        series_id="e1",
        rule=rule,
        starts_at=start,
        ends_at=None,
        timezone_name=tz,
        title="Reunião",
        description=None,
        status="scheduled",
        overrides=overrides,
        window_start=start - timedelta(days=1),
        window_end=start + timedelta(days=days),
    )


def test_a_weekly_rule_produces_future_occurrences():
    """O coração do defeito: antes existia uma linha e zero ocorrências."""
    start = datetime(2026, 8, 17, 14, 0, tzinfo=SAO_PAULO)  # uma segunda-feira
    occurrences = _expand("FREQ=WEEKLY;BYDAY=MO", start, days=28)

    assert len(occurrences) == 5
    for item in occurrences:
        assert item.starts_at.astimezone(SAO_PAULO).weekday() == 0
        assert item.starts_at.astimezone(SAO_PAULO).hour == 14


def test_an_event_without_a_rule_is_its_own_single_occurrence():
    start = datetime(2026, 8, 17, 14, 0, tzinfo=SAO_PAULO)
    assert len(_expand(None, start)) == 1


def test_wall_clock_time_survives_a_daylight_saving_change():
    """Expandir em UTC faria o horário escorregar uma hora na virada."""
    start = datetime(2027, 2, 4, 14, 0, tzinfo=NEW_YORK)  # antes da virada
    occurrences = _expand("FREQ=WEEKLY;BYDAY=TH", start, tz="America/New_York", days=70)

    hours = {item.starts_at.astimezone(NEW_YORK).hour for item in occurrences}
    assert hours == {14}, "o relógio de parede deve permanecer às 14h"

    # E o deslocamento em UTC de fato muda no meio, provando que houve virada.
    offsets = {item.starts_at.astimezone(NEW_YORK).utcoffset() for item in occurrences}
    assert len(offsets) == 2


def test_a_rule_with_no_end_is_bounded_by_the_window():
    start = datetime(2026, 8, 17, 9, 0, tzinfo=SAO_PAULO)
    assert len(_expand("FREQ=DAILY", start, days=10)) == 11


# ── Exceções ─────────────────────────────────────────────────────────────────

def _client_with_series(authenticated_client):
    plan = InterpretationPlan(
        reply="Marquei a reunião semanal.",
        actions=[
            ProposedAction(
                kind="create_event",
                title="Reunião da Ford",
                starts_at=datetime(2026, 8, 17, 14, 0, tzinfo=SAO_PAULO),
                recurrence="toda segunda",
                recurrence_freq="WEEKLY",
                recurrence_byday="MO",
                confidence=0.9,
            )
        ],
    )
    return authenticated_client(plan)


def test_series_is_expanded_by_the_api(authenticated_client):
    client = _client_with_series(authenticated_client)
    assert client.post("/api/interactions", json={"text": "oi"}).status_code == 200

    events = client.get("/api/events", params={"days_ahead": 28}).json()
    assert len(events) > 1
    assert all(item["recurring"] for item in events)
    assert all(item["recurrence"] == "toda segunda" for item in events)
    assert len({item["series_id"] for item in events}) == 1


def test_cancelling_one_occurrence_leaves_the_rest_alone(authenticated_client):
    """“Cancele somente o evento desta semana” — seção 6.3."""
    client = _client_with_series(authenticated_client)
    client.post("/api/interactions", json={"text": "oi"})

    events = client.get("/api/events", params={"days_ahead": 28}).json()
    before = len(events)
    victim = events[1]

    response = client.post(
        f"/api/events/{victim['series_id']}/occurrences/{victim['occurrence_start']}/cancel"
    )
    assert response.status_code == 200

    after = client.get("/api/events", params={"days_ahead": 28}).json()
    assert len(after) == before, "a ocorrência continua visível, porém cancelada"
    cancelled = [item for item in after if item["status"] == "cancelled"]
    assert len(cancelled) == 1
    assert cancelled[0]["occurrence_start"] == victim["occurrence_start"]
    # A regra permanece intacta: as demais seguem agendadas.
    assert all(item["status"] == "scheduled" for item in after if item is not cancelled[0])


def test_cancelling_an_occurrence_of_a_single_event_is_refused(authenticated_client):
    plan = InterpretationPlan(
        reply="Marquei.",
        actions=[
            ProposedAction(
                kind="create_event",
                title="Almoço",
                starts_at=datetime(2026, 8, 18, 12, 0, tzinfo=SAO_PAULO),
                confidence=0.9,
            )
        ],
    )
    client = authenticated_client(plan)
    client.post("/api/interactions", json={"text": "oi"})
    event = client.get("/api/events").json()[0]

    response = client.post(
        f"/api/events/{event['series_id']}/occurrences/2026-08-18T15:00:00+00:00/cancel"
    )
    assert response.status_code == 422


# ── Honestidade ──────────────────────────────────────────────────────────────

def test_unparseable_recurrence_becomes_a_pending_clarification(authenticated_client):
    """Antes, isto virava texto solto e uma afirmação falsa de que se repetia."""
    plan = InterpretationPlan(
        reply="Marquei a reunião.",
        actions=[
            ProposedAction(
                kind="create_event",
                title="Reunião",
                starts_at=datetime(2026, 8, 17, 14, 0, tzinfo=SAO_PAULO),
                recurrence="de vez em quando, quando der",
                confidence=0.9,
            )
        ],
    )
    client = authenticated_client(plan)
    body = client.post("/api/interactions", json={"text": "oi"}).json()

    action = body["actions"][0]
    assert action["status"] == "needs_input"
    assert "se repete" in action["error"]
    # E a resposta apresentada não pode sustentar a repetição sozinha.
    assert "repete" in body["response_text"] or "Ainda não registrei" in body["response_text"]

    # Nenhum evento foi criado com regra inventada.
    assert client.get("/api/events").json() == []


def test_recurrence_description_comes_from_the_rule_not_from_the_model(authenticated_client):
    """O modelo disse uma coisa; o que é gravado vem da regra validada."""
    plan = InterpretationPlan(
        reply="Feito.",
        actions=[
            ProposedAction(
                kind="create_event",
                title="Reunião",
                starts_at=datetime(2026, 8, 17, 14, 0, tzinfo=SAO_PAULO),
                recurrence="isso aí toda santa segunda-feira sem falta",
                recurrence_freq="WEEKLY",
                recurrence_byday="MO",
                confidence=0.9,
            )
        ],
    )
    client = authenticated_client(plan)
    client.post("/api/interactions", json={"text": "oi"})

    event = client.get("/api/events").json()[0]
    assert event["recurrence"] == "toda segunda"
    assert event["rrule"] == "FREQ=WEEKLY;BYDAY=MO"


# ── Migração ─────────────────────────────────────────────────────────────────

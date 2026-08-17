"""Contrato entre o modelo de IA e as ações determinísticas do backend.

Estes testes cobrem a falha que impedia qualquer agendamento: o modelo devolvia
`create_event` sem `starts_at` e o plano inteiro era descartado, derrubando até a
resposta da Jana.
"""

import json
from datetime import UTC, datetime

from jana.schemas import DEFAULT_TIMEZONE, InterpretationPlan, ProposedAction, gemini_plan_schema


def test_incomplete_event_is_reported_not_fatal() -> None:
    action = ProposedAction(kind="create_event", title="Reunião", confidence=1.0)

    assert action.missing_fields() == ["starts_at"]
    assert action.missing_description() == "o horário de início"


def test_complete_event_has_no_gaps() -> None:
    action = ProposedAction(
        kind="create_event",
        title="Reunião",
        starts_at="2026-08-17T13:00:00-03:00",
        confidence=1.0,
    )

    assert action.missing_fields() == []


def test_naive_datetime_assumes_jana_timezone() -> None:
    action = ProposedAction(kind="create_event", title="Reunião", starts_at="2026-08-17 13:00")

    assert action.starts_at is not None
    assert action.starts_at.utcoffset() == DEFAULT_TIMEZONE.utcoffset(
        datetime(2026, 8, 17, 13, 0)
    )


def test_empty_string_means_absent() -> None:
    action = ProposedAction(kind="create_task", title="Tarefa", starts_at="", due_at="")

    assert action.starts_at is None
    assert action.due_at is None


def test_zulu_datetime_is_accepted() -> None:
    action = ProposedAction(kind="create_event", title="X", starts_at="2026-08-17T16:00:00Z")

    assert action.starts_at == datetime(2026, 8, 17, 16, 0, tzinfo=UTC)


def test_one_bad_action_does_not_discard_the_reply() -> None:
    raw = json.dumps(
        {
            "reply": "Marquei e anotei.",
            "summary": "Duas ações",
            "confidence": 0.9,
            "actions": [
                {"kind": "nao_existe", "confidence": 1.0},
                {"kind": "create_task", "title": "Revisar artigo", "confidence": 0.9},
            ],
        }
    )

    plan = InterpretationPlan.parse_lenient(raw)

    assert plan.reply == "Marquei e anotei."
    assert [action.kind for action in plan.actions] == ["create_task"]
    assert len(plan.discarded) == 1


def test_degenerate_title_is_truncated() -> None:
    action = ProposedAction(kind="create_task", title="palavra " * 5_000, confidence=1.0)

    assert action.title is not None
    assert len(action.title) <= 300


def test_out_of_range_confidence_is_clamped() -> None:
    plan = InterpretationPlan.parse_lenient(
        json.dumps({"reply": "ok", "summary": "s", "confidence": 7, "actions": []})
    )

    assert plan.confidence == 1.0


def test_open_view_is_read_from_the_plan() -> None:
    plan = InterpretationPlan.parse_lenient(
        json.dumps(
            {"reply": "Aqui está.", "summary": "s", "confidence": 1, "open_view": "agenda",
             "actions": []}
        )
    )

    assert plan.open_view == "agenda"


def test_unknown_view_is_ignored() -> None:
    """Uma tela inventada pelo modelo não pode virar estado da interface."""
    for value in ["", "dashboard", "configurações", None]:
        plan = InterpretationPlan.parse_lenient(
            json.dumps(
                {"reply": "ok", "summary": "s", "confidence": 1, "open_view": value, "actions": []}
            )
        )
        assert plan.open_view is None


def test_gemini_schema_requires_open_view() -> None:
    schema = gemini_plan_schema()

    assert "open_view" in schema["required"]
    assert "agenda" in schema["properties"]["open_view"]["enum"]
    assert "" in schema["properties"]["open_view"]["enum"]


def test_gemini_schema_forces_dates_to_be_emitted() -> None:
    """O schema do Pydantic usava anyOf + format e o modelo omitia as datas."""
    schema = gemini_plan_schema()
    action = schema["properties"]["actions"]["items"]

    assert "starts_at" in action["required"]
    assert action["properties"]["starts_at"]["type"] == "string"
    assert "anyOf" not in json.dumps(schema)
    assert "date-time" not in json.dumps(schema)

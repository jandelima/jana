from sqlalchemy import select

from jana.models import ActionRecord, Interaction, Task, UsageRecord
from jana.schemas import InterpretationPlan, ProposedAction


def test_interaction_preserves_original_and_applies_task(authenticated_client) -> None:
    plan = InterpretationPlan(
        reply="Criei a tarefa de revisar o artigo até sexta.",
        summary="Criar tarefa com prazo",
        confidence=0.96,
        actions=[
            ProposedAction(
                kind="create_task",
                title="Revisar o artigo",
                due_at="2026-08-21T23:59:00-03:00",
                confidence=0.96,
            )
        ],
    )
    client = authenticated_client(plan)

    response = client.post(
        "/api/interactions",
        json={"text": "Tenho que revisar o artigo até sexta."},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["original_text"] == "Tenho que revisar o artigo até sexta."
    assert body["actions"][0]["status"] == "applied"
    assert body["actions"][0]["entity_type"] == "tasks"

    factory = client.app.state.session_factory
    with factory() as session:
        assert session.scalar(select(Interaction)).original_text == body["original_text"]
        assert session.scalar(select(Task)).title == "Revisar o artigo"
        assert session.scalar(select(ActionRecord)).status == "applied"
        usage = session.scalar(select(UsageRecord))
        assert usage.input_tokens == 10
        assert usage.output_tokens == 5


def test_uncertain_action_is_recorded_but_not_applied(authenticated_client) -> None:
    plan = InterpretationPlan(
        reply="Entendi uma possível tarefa. Quer que eu registre?",
        summary="Possível tarefa",
        confidence=0.55,
        clarification_question="Quer transformar isso em tarefa?",
        actions=[
            ProposedAction(
                kind="create_task",
                title="Investigar a abordagem",
                confidence=0.55,
                requires_confirmation=True,
            )
        ],
    )
    client = authenticated_client(plan)

    response = client.post("/api/interactions", json={"text": "Talvez eu devesse olhar isso."})

    assert response.status_code == 200
    assert response.json()["actions"][0]["status"] == "proposed"
    with client.app.state.session_factory() as session:
        assert session.scalar(select(Task)) is None
        assert session.scalar(select(ActionRecord)).status == "proposed"


def test_lists_interactions_and_tasks(authenticated_client) -> None:
    plan = InterpretationPlan(
        reply="Anotado.",
        summary="Criar tarefa",
        confidence=0.98,
        actions=[
            ProposedAction(kind="create_task", title="Preparar apresentação", confidence=0.98)
        ],
    )
    client = authenticated_client(plan)
    response = client.post("/api/interactions", json={"text": "Prepare a apresentação"})
    assert response.status_code == 200

    interactions = client.get("/api/interactions")
    tasks = client.get("/api/tasks")

    assert interactions.status_code == 200
    assert interactions.json()[0]["original_text"] == "Prepare a apresentação"
    assert tasks.status_code == 200
    assert tasks.json()[0]["title"] == "Preparar apresentação"

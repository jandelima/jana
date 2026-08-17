from sqlalchemy import select

from jana.models import ActionRecord, CalendarEvent, Interaction, Task, UsageRecord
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


def test_confirms_and_undoes_proposed_action(authenticated_client) -> None:
    plan = InterpretationPlan(
        reply="Posso registrar isso como tarefa.",
        summary="Propor tarefa",
        confidence=0.6,
        actions=[
            ProposedAction(
                kind="create_task",
                title="Conversar com o laboratório",
                confidence=0.6,
                requires_confirmation=True,
            )
        ],
    )
    client = authenticated_client(plan)
    created = client.post("/api/interactions", json={"text": "Talvez falar com o laboratório"})
    action_id = created.json()["actions"][0]["id"]

    confirmed = client.post(f"/api/actions/{action_id}/confirm")
    assert confirmed.status_code == 200
    assert confirmed.json()["action"]["status"] == "applied"
    assert client.get("/api/tasks").json()[0]["status"] == "pending"

    undone = client.post(f"/api/actions/{action_id}/undo")
    assert undone.status_code == 200
    assert undone.json()["action"]["status"] == "undone"
    assert client.get("/api/tasks").json()[0]["status"] == "archived"


def test_updates_existing_task_and_restores_action_cards(authenticated_client) -> None:
    plan = InterpretationPlan(
        reply="Concluí a tarefa.",
        summary="Concluir tarefa existente",
        confidence=0.99,
        actions=[
            ProposedAction(
                kind="complete_task",
                target_hint="Preparar a apresentação",
                confidence=0.99,
            )
        ],
    )
    client = authenticated_client(plan)
    with client.app.state.session_factory() as session:
        session.add(Task(title="Preparar a apresentação"))
        session.commit()

    response = client.post("/api/interactions", json={"text": "Terminei a apresentação"})

    assert response.status_code == 200
    assert client.get("/api/tasks").json()[0]["status"] == "completed"
    history = client.get("/api/interactions").json()
    assert history[-1]["actions"][0]["kind"] == "complete_task"


def test_deduplicates_active_tasks(authenticated_client) -> None:
    plan = InterpretationPlan(
        reply="Anotado.",
        summary="Criar tarefa",
        confidence=0.98,
        actions=[ProposedAction(kind="create_task", title="Revisar artigo", confidence=0.98)],
    )
    client = authenticated_client(plan)

    assert (
        client.post("/api/interactions", json={"text": "Preciso revisar o artigo"}).status_code
        == 200
    )
    duplicate = client.post("/api/interactions", json={"text": "Anota revisar artigo"})

    assert duplicate.json()["actions"][0]["status"] == "deduplicated"
    assert len(client.get("/api/tasks").json()) == 1


def test_open_view_reaches_the_interface(authenticated_client) -> None:
    """Pedir para ver algo abre a superfície: navegar é conversar."""
    plan = InterpretationPlan(
        reply="Aqui está sua agenda.",
        summary="Mostrar agenda",
        confidence=1.0,
        open_view="agenda",
        actions=[],
    )
    client = authenticated_client(plan)

    response = client.post("/api/interactions", json={"text": "Me mostra a agenda."})

    assert response.status_code == 200
    assert response.json()["open_view"] == "agenda"


def test_event_without_time_stays_pending_instead_of_failing(authenticated_client) -> None:
    """Regressão: o modelo devolve create_event sem starts_at e afirma ter agendado.

    Antes, isso derrubava o plano inteiro e a interação virava `failed` sem
    resposta nenhuma para o usuário.
    """
    plan = InterpretationPlan(
        reply="Agendei a reunião para amanhã às 13:00.",
        summary="Criar evento",
        confidence=1.0,
        actions=[ProposedAction(kind="create_event", title="Reunião", confidence=1.0)],
    )
    client = authenticated_client(plan)

    response = client.post("/api/interactions", json={"text": "Marca uma reunião amanhã"})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["actions"][0]["status"] == "needs_input"
    assert body["actions"][0]["error"] == "o horário de início"
    # A resposta não pode afirmar que agendou algo que não foi registrado.
    assert "faltou o horário de início" in body["response_text"]
    assert client.get("/api/events").json() == []

    with client.app.state.session_factory() as session:
        assert session.scalar(select(Interaction)).status == "completed"
        assert session.scalar(select(CalendarEvent)) is None


def test_confirming_incomplete_action_explains_the_gap(authenticated_client) -> None:
    plan = InterpretationPlan(
        reply="Agendei.",
        summary="Criar evento",
        confidence=1.0,
        actions=[ProposedAction(kind="create_event", title="Reunião", confidence=1.0)],
    )
    client = authenticated_client(plan)
    created = client.post("/api/interactions", json={"text": "Marca uma reunião"})
    action_id = created.json()["actions"][0]["id"]

    confirmed = client.post(f"/api/actions/{action_id}/confirm")

    assert confirmed.status_code == 409
    assert "horário de início" in confirmed.json()["detail"]


def test_lists_events(authenticated_client) -> None:
    plan = InterpretationPlan(
        reply="Marquei.",
        summary="Criar evento",
        confidence=0.99,
        actions=[
            ProposedAction(
                kind="create_event",
                title="Reunião do laboratório",
                starts_at="2026-08-20T10:00:00-03:00",
                confidence=0.99,
            )
        ],
    )
    client = authenticated_client(plan)
    client.post("/api/interactions", json={"text": "Reunião quinta às dez"})

    response = client.get("/api/events")
    assert response.status_code == 200
    assert response.json()[0]["title"] == "Reunião do laboratório"
    with client.app.state.session_factory() as session:
        assert session.scalar(select(CalendarEvent)) is not None

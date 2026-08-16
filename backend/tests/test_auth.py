from fastapi.testclient import TestClient

from jana.schemas import InterpretationPlan


def test_setup_creates_session_and_protects_interactions(app_factory) -> None:
    app = app_factory(
        InterpretationPlan(reply="Tudo certo.", summary="Sem ação", confidence=1, actions=[])
    )

    anonymous = TestClient(app)
    assert anonymous.post("/api/interactions", json={"text": "Oi"}).status_code == 401

    response = anonymous.post("/api/auth/setup", json={"password": "uma-senha-segura"})
    assert response.status_code == 204
    assert anonymous.post("/api/interactions", json={"text": "Oi"}).status_code == 200


def test_setup_cannot_overwrite_existing_password(app_factory) -> None:
    app = app_factory(
        InterpretationPlan(reply="Tudo certo.", summary="Sem ação", confidence=1, actions=[])
    )
    client = TestClient(app)

    assert client.post("/api/auth/setup", json={"password": "uma-senha-segura"}).status_code == 204
    assert (
        client.post("/api/auth/setup", json={"password": "outra-senha-segura"}).status_code == 409
    )

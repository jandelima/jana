from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from jana.config import Settings
from jana.interpreter import InterpretationResult
from jana.main import create_app
from jana.schemas import InterpretationPlan


class StubInterpreter:
    def __init__(self, plan: InterpretationPlan) -> None:
        self.plan = plan

    def interpret(self, text: str, context: str) -> InterpretationResult:
        assert text
        assert "current_datetime" in context
        return InterpretationResult(
            plan=self.plan,
            provider="stub",
            model="stub-model",
            usage={"total_input_tokens": 10, "total_output_tokens": 5},
        )


@pytest.fixture
def app_factory(tmp_path: Path):
    def _create(plan: InterpretationPlan, **providers):
        settings = Settings(
            database_url=f"sqlite:///{tmp_path / 'test.db'}",
            session_hours=1,
        )
        return create_app(settings=settings, interpreter=StubInterpreter(plan), **providers)

    return _create


@pytest.fixture
def authenticated_client(app_factory):
    def _create(plan: InterpretationPlan) -> TestClient:
        client = TestClient(app_factory(plan))
        response = client.post("/api/auth/setup", json={"password": "uma-senha-segura"})
        assert response.status_code == 204
        return client

    return _create

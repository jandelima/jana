import os

import pytest

from jana.interpreter import GeminiInterpreter

pytestmark = pytest.mark.skipif(
    os.getenv("JANA_RUN_GEMINI_CONTRACT") != "1",
    reason="teste real e pago; habilite explicitamente com JANA_RUN_GEMINI_CONTRACT=1",
)


def test_gemini_returns_the_current_action_contract() -> None:
    api_key = os.environ["JANA_GEMINI_API_KEY"]
    model = os.getenv("JANA_GEMINI_MODEL", "gemini-3.6-flash")
    result = GeminiInterpreter(api_key, model).interpret(
        "Crie a tarefa revisar o contrato amanhã.",
        '{"current_datetime":"2026-08-16T10:00:00-03:00","timezone":"America/Sao_Paulo"}',
    )

    assert result.plan.reply
    assert result.plan.actions
    assert result.plan.actions[0].kind == "create_task"

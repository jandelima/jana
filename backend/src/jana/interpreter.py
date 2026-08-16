from dataclasses import dataclass, field
from typing import Protocol

from google import genai

from jana.schemas import InterpretationPlan


@dataclass(slots=True)
class InterpretationResult:
    plan: InterpretationPlan
    provider: str
    model: str
    usage: dict = field(default_factory=dict)


class Interpreter(Protocol):
    def interpret(self, text: str, context: str) -> InterpretationResult: ...


SYSTEM_INSTRUCTION = """
Você é o componente de interpretação da Jana, uma assistente pessoal brasileira.
Extraia intenções e proponha ações estruturadas. O backend, não você, executará as ações.
Preserve a fala original. Uma entrada pode gerar várias ações.
Use datas ISO 8601 com fuso quando houver data. O fuso padrão é America/Sao_Paulo.
Se a intenção for clara e de baixo impacto, proponha a ação sem confirmação.
Se houver ambiguidade material, marque requires_confirmation e faça uma pergunta específica.
Responda em português brasileiro, de forma natural e concisa.
""".strip()


class GeminiInterpreter:
    def __init__(self, api_key: str, model: str) -> None:
        self._client = genai.Client(api_key=api_key)
        self._model = model

    def interpret(self, text: str, context: str) -> InterpretationResult:
        prompt = f"Contexto recuperado:\n{context}\n\nEntrada do usuário:\n{text}"
        response = self._client.interactions.create(
            model=self._model,
            input=prompt,
            system_instruction=SYSTEM_INSTRUCTION,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": InterpretationPlan.model_json_schema(),
            },
        )
        plan = InterpretationPlan.model_validate_json(response.output_text)
        usage = response.usage.model_dump(mode="json") if response.usage else {}
        return InterpretationResult(
            plan=plan,
            provider="google",
            model=self._model,
            usage=usage,
        )


class MissingApiKeyInterpreter:
    def interpret(self, text: str, context: str) -> InterpretationResult:
        del text, context
        raise RuntimeError("Configure JANA_GEMINI_API_KEY para conversar com Jana.")

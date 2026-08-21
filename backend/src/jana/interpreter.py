import time
from dataclasses import dataclass, field
from typing import Protocol

from google import genai
from google.genai import types

from jana.provider_errors import friendly_message, is_retryable, retry_delay
from jana.schemas import InterpretationPlan, gemini_plan_schema

# Uma chamada de raciocínio que passa disso está pendurada, não lenta. Sem este
# limite o turno ficava "organizando" para sempre.
REQUEST_TIMEOUT_MS = 60_000
MAX_ATTEMPTS = 3

# Retentar é útil para instabilidade curta. Não é útil para cota: esperar a
# janela inteira que o provedor sugere deixaria o usuário mais de um minuto
# olhando para a Jana "pensando". Acima deste orçamento, falhamos na hora e
# explicamos o motivo, que é uma resposta melhor do que uma espera longa.
MAX_RETRY_WAIT = 6.0
MAX_TOTAL_WAIT = 12.0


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
Use os IDs fornecidos no contexto para atualizar entidades existentes, confirmar propostas e
desfazer ações. Nunca invente IDs. Prefira atualizar ou adicionar progresso a criar duplicatas.
Quando o usuário corrigir algo que acabou de dizer, identifique a entidade recente e proponha
update_task, update_event, update_project ou update_objective. Para conclusão use complete_task;
para cancelamento de evento use cancel_event. Para retirar um item da visão cotidiana sem apagar
seu histórico, use a ação archive correspondente. "Pode fazer" pode confirmar a proposta mais
recente com confirm_action. Pedidos para voltar atrás usam undo_action.
Todos os campos obrigatórios devem ser emitidos sempre. Quando um campo não se aplicar,
devolva "" — nunca omita a chave.
Datas e horários vão em ISO 8601 com fuso, calculados a partir de current_datetime do
contexto. O fuso padrão é America/Sao_Paulo. "amanhã às 13h" vira uma data absoluta.
create_event exige starts_at preenchido. Se o usuário não disser o horário, deixe
starts_at como "", marque requires_confirmation e pergunte o horário em
clarification_question. Nunca afirme na reply que agendou algo sem starts_at.
Quando o usuário disser que algo se repete, preencha recurrence_freq e, em
WEEKLY, também recurrence_byday. "toda segunda" é FREQ=WEEKLY com BYDAY=MO.
Nunca afirme na reply que um compromisso passou a se repetir sem ter preenchido
recurrence_freq: o backend só consegue cumprir a repetição a partir dela.
Quando o usuário pedir para ver uma lista, preencha open_view e responda de forma
breve, sem recitar os itens: a tela já vai mostrá-los.
Se a intenção for clara e de baixo impacto, proponha a ação sem confirmação.
Se houver ambiguidade material, marque requires_confirmation e faça uma pergunta específica.
Responda em português brasileiro, de forma natural e concisa.
""".strip()


class GeminiInterpreter:
    def __init__(self, api_key: str, model: str) -> None:
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS),
        )
        self._model = model
        self._schema = gemini_plan_schema()

    def interpret(self, text: str, context: str) -> InterpretationResult:
        prompt = f"Contexto recuperado:\n{context}\n\nEntrada do usuário:\n{text}"
        response = self._call(prompt)
        plan = InterpretationPlan.parse_lenient(response.output_text)
        usage = response.usage.model_dump(mode="json") if response.usage else {}
        return InterpretationResult(
            plan=plan,
            provider="google",
            model=self._model,
            usage=usage,
        )

    def _call(self, prompt: str):
        waited = 0.0
        for attempt in range(MAX_ATTEMPTS):
            try:
                return self._client.interactions.create(
                    model=self._model,
                    input=prompt,
                    system_instruction=SYSTEM_INSTRUCTION,
                    response_format={
                        "type": "text",
                        "mime_type": "application/json",
                        "schema": self._schema,
                    },
                )
            except Exception as exc:
                if not is_retryable(exc) or attempt == MAX_ATTEMPTS - 1:
                    raise RuntimeError(friendly_message(exc)) from exc
                delay = retry_delay(exc, attempt)
                if delay > MAX_RETRY_WAIT or waited + delay > MAX_TOTAL_WAIT:
                    raise RuntimeError(friendly_message(exc)) from exc
                waited += delay
                time.sleep(delay)
        raise RuntimeError("Não consegui falar com o provedor de IA.")


class MissingApiKeyInterpreter:
    def interpret(self, text: str, context: str) -> InterpretationResult:
        del text, context
        raise RuntimeError("Configure JANA_GEMINI_API_KEY para conversar com Jana.")

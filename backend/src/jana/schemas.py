import json
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, Field

from jana.recurrence import InvalidRecurrence, build_rrule, parse_phrase
from jana.timeconv import DEFAULT_TIMEZONE
from jana.timeconv import parse_datetime as _coerce_datetime

# Salvaguarda contra degeneração do modelo: já observamos um título com milhares
# de palavras repetidas. Truncar aqui evita poluir o banco e a interface.
MAX_TITLE = 300
MAX_TEXT = 8_000

_EMPTY = {"", "none", "null", "n/a", "nao se aplica", "não se aplica", "-"}

__all__ = ["DEFAULT_TIMEZONE"]


def _coerce_text(limit: int):
    def _inner(value: Any) -> str | None:
        if value is None:
            return None
        text = " ".join(str(value).split())
        if text.casefold() in _EMPTY:
            return None
        return text[:limit]

    return _inner


LenientDatetime = Annotated[datetime | None, BeforeValidator(_coerce_datetime)]
ShortText = Annotated[str | None, BeforeValidator(_coerce_text(MAX_TITLE))]
LongText = Annotated[str | None, BeforeValidator(_coerce_text(MAX_TEXT))]

ActionKind = Literal[
    "create_task",
    "update_task",
    "complete_task",
    "archive_task",
    "create_event",
    "update_event",
    "cancel_event",
    "archive_event",
    "create_project",
    "update_project",
    "archive_project",
    "create_objective",
    "update_objective",
    "archive_objective",
    "add_progress",
    "confirm_action",
    "undo_action",
    "no_action",
]


_TARGETED_KINDS = {
    "update_task",
    "complete_task",
    "archive_task",
    "update_event",
    "cancel_event",
    "archive_event",
    "update_project",
    "archive_project",
    "update_objective",
    "archive_objective",
    "confirm_action",
    "undo_action",
}

# Rótulos legíveis para explicar ao usuário o que faltou, em vez de devolver
# o nome cru do campo.
FIELD_LABELS = {
    "title": "o título",
    "starts_at": "o horário de início",
    "content": "o conteúdo do progresso",
    "target": "qual item você quis dizer",
    "recurrence": "como exatamente ele se repete",
}


class ProposedAction(BaseModel):
    kind: ActionKind
    title: ShortText = None
    description: LongText = None
    content: LongText = None
    due_at: LenientDatetime = None
    scheduled_for: LenientDatetime = None
    starts_at: LenientDatetime = None
    ends_at: LenientDatetime = None
    # Frase original do usuário sobre repetição. Serve como procedência e como
    # entrada da rede de segurança; não é a regra.
    recurrence: ShortText = None
    # Regra estruturada. O modelo propõe, o backend valida e converte em RRULE.
    recurrence_freq: ShortText = None
    recurrence_interval: int | None = None
    recurrence_byday: ShortText = None
    recurrence_count: int | None = None
    recurrence_until: LenientDatetime = None
    target_hint: ShortText = None
    target_id: ShortText = None
    status: ShortText = None
    confidence: float = Field(default=0.5, ge=0, le=1)
    requires_confirmation: bool = False

    def resolved_rrule(self) -> str | None:
        """RRULE derivado desta ação, ou ``None`` se não houver recorrência.

        Levanta ``InvalidRecurrence`` quando há intenção clara de repetição que
        não pôde virar regra — o que vira pendência, nunca uma afirmação falsa.
        """
        if self.recurrence_freq:
            return build_rrule(
                self.recurrence_freq,
                interval=self.recurrence_interval,
                byday=self.recurrence_byday,
                count=self.recurrence_count,
                until=self.recurrence_until,
            )
        if self.recurrence:
            rule = parse_phrase(self.recurrence)
            if rule:
                return rule
            raise InvalidRecurrence(
                f"Não consegui transformar “{self.recurrence}” numa regra de repetição."
            )
        return None

    def recurrence_problem(self) -> str | None:
        try:
            self.resolved_rrule()
        except InvalidRecurrence as exc:
            return str(exc)
        return None

    def missing_fields(self) -> list[str]:
        """Campos essenciais que faltam para esta ação poder ser executada.

        Uma ação incompleta não é um erro fatal: ela vira uma proposta pendente
        de esclarecimento, como exige a seção 4.4 da especificação.
        """
        missing: list[str] = []
        if self.kind in {"create_task", "create_project", "create_objective"} and not self.title:
            missing.append("title")
        if self.kind == "create_event":
            if not self.title:
                missing.append("title")
            if not self.starts_at:
                missing.append("starts_at")
        if self.kind == "add_progress" and not self.content:
            missing.append("content")
        if self.kind in _TARGETED_KINDS and not (self.target_id or self.target_hint):
            missing.append("target")
        # Repetição pedida que o backend não sabe cumprir é pendência, não um
        # detalhe a ignorar: sem isto a Jana volta a afirmar que o compromisso
        # se repete enquanto grava apenas uma linha solta.
        if self.kind in {"create_event", "update_event"} and self.recurrence_problem():
            missing.append("recurrence")
        return missing

    def missing_description(self) -> str:
        return " e ".join(FIELD_LABELS.get(field, field) for field in self.missing_fields())


VIEWS = ("agenda", "tarefas", "projetos", "objetivos", "registro")


def _coerce_view(value: Any) -> str | None:
    text = _coerce_text(40)(value)
    return text.casefold() if text and text.casefold() in VIEWS else None


class InterpretationPlan(BaseModel):
    reply: str = ""
    summary: str = ""
    confidence: float = Field(default=0.5, ge=0, le=1)
    clarification_question: str | None = None
    actions: list[ProposedAction] = Field(default_factory=list)
    discarded: list[str] = Field(default_factory=list)
    # Pedir para *ver* algo não é uma ação de domínio: não altera nada e não
    # entra no histórico auditável. É uma intenção de apresentação.
    open_view: str | None = None

    @classmethod
    def parse_lenient(cls, raw: str) -> "InterpretationPlan":
        """Interpreta a resposta do modelo sem deixar uma ação ruim matar o turno.

        Uma única ação malformada não pode descartar a resposta da Jana nem as
        demais ações válidas. O que não for aproveitável fica registrado em
        ``discarded`` para manter a rastreabilidade exigida pela seção 22.
        """
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError("O modelo não devolveu JSON válido.") from exc
        if not isinstance(data, dict):
            raise ValueError("O modelo não devolveu um objeto JSON.")

        actions: list[ProposedAction] = []
        discarded: list[str] = []
        for item in data.get("actions") or []:
            try:
                actions.append(ProposedAction.model_validate(item))
            except Exception as exc:  # noqa: BLE001 - qualquer falha vira descarte
                discarded.append(f"{_action_label(item)}: {exc}"[:500])

        raw_confidence = data.get("confidence")
        confidence = (
            min(1.0, max(0.0, float(raw_confidence)))
            if isinstance(raw_confidence, int | float)
            else 0.5
        )
        return cls(
            reply=_coerce_text(MAX_TEXT)(data.get("reply")) or "",
            summary=_coerce_text(MAX_TEXT)(data.get("summary")) or "",
            confidence=confidence,
            clarification_question=_coerce_text(MAX_TEXT)(data.get("clarification_question")),
            actions=actions,
            discarded=discarded,
            open_view=_coerce_view(data.get("open_view")),
        )


def _action_label(item: Any) -> str:
    if isinstance(item, dict):
        return str(item.get("kind") or "ação desconhecida")
    return "ação inválida"


_ISO_HINT = (
    "Data e hora completas em ISO 8601 com fuso, por exemplo "
    "2026-08-17T13:00:00-03:00. Calcule a data absoluta a partir de "
    "current_datetime do contexto. Use \"\" quando não se aplicar."
)

# Campos que o modelo é obrigado a emitir. Marcá-los como obrigatórios (com ""
# significando "não se aplica") é o que faz o Gemini realmente devolver datas:
# com campos opcionais e `anyOf`/`format: date-time` ele simplesmente os omitia,
# e todo horário informado pelo usuário era perdido em silêncio.
_REQUIRED_ACTION_FIELDS = [
    "kind",
    "title",
    "starts_at",
    "ends_at",
    "due_at",
    "content",
    "target_hint",
    "confidence",
    "requires_confirmation",
]


def gemini_plan_schema() -> dict:
    """Schema plano e explícito para structured output do Gemini.

    Deliberadamente não é ``InterpretationPlan.model_json_schema()``: o schema
    gerado pelo Pydantic usa ``anyOf`` com ``format: date-time`` para todo campo
    opcional, e nesse formato o modelo omitia ``starts_at`` mesmo afirmando ter
    agendado o compromisso.
    """
    action = {
        "type": "object",
        "propertyOrdering": _REQUIRED_ACTION_FIELDS
        + [
            "description",
            "recurrence",
            "recurrence_freq",
            "recurrence_interval",
            "recurrence_byday",
            "recurrence_count",
            "recurrence_until",
            "target_id",
        ],
        "properties": {
            "kind": {"type": "string", "enum": list(ActionKind.__args__)},
            "title": {
                "type": "string",
                "maxLength": MAX_TITLE,
                "description": (
                    "Título curto e objetivo do item, no máximo uma linha. "
                    'Use "" quando não se aplicar. Nunca repita palavras.'
                ),
            },
            "starts_at": {
                "type": "string",
                "description": f"Início do compromisso. {_ISO_HINT} Obrigatório em create_event.",
            },
            "ends_at": {"type": "string", "description": f"Fim do compromisso. {_ISO_HINT}"},
            "due_at": {"type": "string", "description": f"Prazo da tarefa. {_ISO_HINT}"},
            "content": {
                "type": "string",
                "description": 'Texto do progresso em add_progress. Use "" nos demais casos.',
            },
            "target_hint": {
                "type": "string",
                "description": (
                    "Nome do item existente afetado, quando não houver target_id. "
                    'Use "" ao criar algo novo.'
                ),
            },
            "confidence": {
                "type": "number",
                "description": "Confiança nesta interpretação, de 0 a 1.",
            },
            "requires_confirmation": {
                "type": "boolean",
                "description": "true somente quando houver ambiguidade material.",
            },
            "description": {"type": "string", "description": "Detalhe opcional."},
            "recurrence": {
                "type": "string",
                "description": (
                    'Frase original do usuário sobre repetição, ex. "toda quinta". '
                    '"" se não houver. Preencha também os campos recurrence_* '
                    "sempre que houver repetição."
                ),
            },
            "recurrence_freq": {
                "type": "string",
                "enum": ["", "DAILY", "WEEKLY", "MONTHLY", "YEARLY"],
                "description": (
                    "Frequência da repetição. Obrigatória sempre que o usuário disser "
                    'que algo se repete. "" quando o compromisso for único.'
                ),
            },
            "recurrence_interval": {
                "type": "integer",
                "description": (
                    'A cada quantos períodos. 1 para "toda semana", '
                    '2 para "a cada duas semanas".'
                ),
            },
            "recurrence_byday": {
                "type": "string",
                "description": (
                    "Dias da semana em WEEKLY, separados por vírgula: MO,TU,WE,TH,FR,SA,SU. "
                    '"" nas demais frequências.'
                ),
            },
            "recurrence_count": {
                "type": "integer",
                "description": "Número total de repetições, quando o usuário disser um limite.",
            },
            "recurrence_until": {
                "type": "string",
                "description": f"Data final da repetição, quando houver. {_ISO_HINT}",
            },
            "target_id": {
                "type": "string",
                "description": 'ID exato vindo do contexto. Nunca invente. "" se não houver.',
            },
        },
        "required": _REQUIRED_ACTION_FIELDS,
    }
    return {
        "type": "object",
        "propertyOrdering": [
            "reply",
            "summary",
            "confidence",
            "open_view",
            "clarification_question",
            "actions",
        ],
        "properties": {
            "open_view": {
                "type": "string",
                "enum": ["", *VIEWS],
                "description": (
                    'Preencha quando o usuário pedir para VER algo — "me mostra a agenda", '
                    '"quais são minhas tarefas", "abre os projetos". Use "" quando ele '
                    "apenas registrar ou perguntar algo que você responde falando."
                ),
            },
            "reply": {
                "type": "string",
                "description": (
                    "Resposta falada para o usuário, em português brasileiro, natural e "
                    "concisa. Só afirme que algo foi agendado ou criado se a ação "
                    "correspondente estiver completa."
                ),
            },
            "summary": {"type": "string", "description": "Resumo interno de uma linha."},
            "confidence": {"type": "number", "description": "Confiança geral, de 0 a 1."},
            "clarification_question": {
                "type": "string",
                "description": 'Pergunta específica quando faltar informação. "" se não houver.',
            },
            "actions": {"type": "array", "items": action},
        },
        "required": ["reply", "summary", "confidence", "open_view", "actions"],
    }


class InteractionCreate(BaseModel):
    text: str = Field(min_length=1, max_length=50_000)
    modality: Literal["text", "voice"] = "text"


class AppliedAction(BaseModel):
    id: str
    kind: str
    status: str
    confidence: float
    entity_type: str | None
    entity_id: str | None
    payload: dict
    reversible: bool = False
    error: str | None = None


class InteractionResponse(BaseModel):
    id: str
    original_text: str
    response_text: str
    status: str
    created_at: datetime
    actions: list[AppliedAction]
    open_view: str | None = None


class InteractionSummary(BaseModel):
    id: str
    original_text: str
    response_text: str | None
    status: str
    created_at: datetime
    actions: list[AppliedAction] = Field(default_factory=list)


class TaskSummary(BaseModel):
    id: str
    title: str
    description: str | None
    status: str
    due_at: datetime | None
    scheduled_for: datetime | None
    created_at: datetime


class EventSummary(BaseModel):
    """Uma ocorrência concreta da agenda.

    Séries recorrentes não existem como linhas: são expandidas na leitura. Para
    um evento único, ``id`` continua sendo o identificador da entidade, de modo
    que o PATCH existente segue funcionando. Para uma ocorrência de série, ``id``
    é composto e a alteração precisa dizer se afeta uma data ou a regra inteira.
    """

    id: str
    series_id: str
    occurrence_start: datetime | None = None
    recurring: bool = False
    overridden: bool = False
    title: str
    description: str | None
    starts_at: datetime
    ends_at: datetime | None
    recurrence: str | None
    rrule: str | None = None
    status: str
    created_at: datetime


class ProjectSummary(BaseModel):
    id: str
    name: str
    description: str | None
    status: str
    created_at: datetime


class ObjectiveSummary(BaseModel):
    id: str
    title: str
    description: str | None
    status: str
    created_at: datetime


class ContextRef(BaseModel):
    """Uma ponta de aresta, como a interface precisa vê-la."""

    type: str
    id: str
    role: str
    origin: str
    rationale: str | None = None
    confidence: float = 1.0


class ProgressSummary(BaseModel):
    id: str
    content: str
    kind: str
    # Substitui os antigos task_id/project_id/objective_id: um relato pode
    # pertencer a vários contextos ao mesmo tempo, conforme a seção 6.11.
    contexts: list[ContextRef] = Field(default_factory=list)
    created_at: datetime


class EntityPatch(BaseModel):
    """Alteração vinda da interface.

    As datas usam o mesmo coercitor tolerante do contrato da IA: um cliente pode
    mandar hora civil sem fuso, e ela é interpretada no fuso padrão da Jana antes
    de chegar à persistência, que só aceita datetime consciente.
    """

    title: str | None = Field(default=None, max_length=300)
    description: str | None = None
    status: str | None = None
    due_at: LenientDatetime = None
    scheduled_for: LenientDatetime = None
    starts_at: LenientDatetime = None
    ends_at: LenientDatetime = None


class ActionMutationResponse(BaseModel):
    action: AppliedAction


class AuthStatus(BaseModel):
    configured: bool
    authenticated: bool


class PasswordInput(BaseModel):
    password: str = Field(min_length=8, max_length=200)

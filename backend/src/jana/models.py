from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import JSON, Float, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from jana.database import Base
from jana.sqltypes import UTCDateTime


def utc_now() -> datetime:
    return datetime.now(UTC)


def new_id() -> str:
    return str(uuid4())


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)


class AuthSession(Base):
    __tablename__ = "auth_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, index=True)


class Interaction(Base):
    __tablename__ = "interactions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    modality: Mapped[str] = mapped_column(String(20), default="text")
    original_text: Mapped[str] = mapped_column(Text)
    response_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="received")
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime, default=utc_now, index=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="pending", index=True)
    due_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    scheduled_for: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="active", index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)


class Objective(Base):
    __tablename__ = "objectives"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="active", index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)


class CalendarEvent(Base):
    __tablename__ = "calendar_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    starts_at: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    ends_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    # Fuso civil pretendido pelo usuário. O instante acima é derivado dele; sem
    # guardá-lo, "toda quinta às 14h" perde o sentido se a regra do fuso mudar.
    timezone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # Regra RFC 5545. É a fonte de verdade da recorrência.
    rrule: Mapped[str | None] = mapped_column(String(300), nullable=True)
    # Descrição legível **derivada** da regra pelo backend, nunca copiada do que
    # o modelo disse. Antes esta coluna guardava texto solto que ninguém
    # expandia, e era isso que sustentava a afirmação falsa de que o compromisso
    # se repetia.
    recurrence: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="scheduled", index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)


class CalendarEventOverride(Base):
    """Uma ocorrência que desvia da regra da série.

    Equivale ao ``RECURRENCE-ID`` do RFC 5545: ``occurrence_start`` identifica
    qual ocorrência da regra está sendo alterada, e os campos anuláveis
    sobrescrevem apenas o que mudou. Cancelar uma única data — "cancele só o
    evento desta semana" — é uma sobrescrita com ``status='cancelled'``, que é o
    papel do ``EXDATE``.

    Só o desvio vira linha. A regra continua intacta e as demais ocorrências
    seguem sendo calculadas.
    """

    __tablename__ = "calendar_event_overrides"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    event_id: Mapped[str] = mapped_column(
        ForeignKey("calendar_events.id", ondelete="CASCADE"), index=True
    )
    occurrence_start: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    starts_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    title: Mapped[str | None] = mapped_column(String(300), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)

    __table_args__ = (
        UniqueConstraint("event_id", "occurrence_start", name="uq_event_occurrence"),
    )


class ProgressEntry(Base):
    """Um relato de progresso, decisão, bloqueio ou caminho descartado.

    Não carrega mais o contexto a que pertence: as três chaves estrangeiras
    anuláveis foram substituídas por arestas em ``context_links``, porque a
    seção 6.11 exige que um registro possa pertencer a vários contextos ao mesmo
    tempo.
    """

    __tablename__ = "progress_entries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    content: Mapped[str] = mapped_column(Text)
    # Distingue relato comum de decisão, bloqueio e caminho descartado (§6.9).
    kind: Mapped[str] = mapped_column(String(30), default="note", index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)


class ContextLink(Base):
    """Aresta tipada e atribuída entre um registro e um contexto.

    Substitui o padrão de chaves estrangeiras anuláveis mutuamente exclusivas —
    o *exclusive arc* — que force cada registro a um único pai e que a seção 6.11
    proíbe. Aqui uma mesma entrada pode se ligar simultaneamente a uma tarefa, a
    um projeto e a um objetivo.

    A aresta guarda também *como* foi criada. A seção 6.8 exige preservar a
    justificativa de uma vinculação automática, e a seção 22 exige que a ação da
    Jana seja auditável: sem ``origin``, ``rationale`` e ``confidence`` não há
    como responder depois por que a Jana achou que aquele relato era do
    laboratório.

    Limitação assumida: o alvo é polimórfico, então o SQLite não consegue impor
    integridade referencial sobre ele. A validação é feita na aplicação, contra
    o registro de tipos vinculáveis. A alternativa que preservaria integridade
    seria uma tabela supertipo que todas as entidades referenciassem; foi
    considerada e adiada por custo desproporcional para um produto local
    monousuário.
    """

    __tablename__ = "context_links"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source_type: Mapped[str] = mapped_column(String(40), index=True)
    source_id: Mapped[str] = mapped_column(String(36), index=True)
    target_type: Mapped[str] = mapped_column(String(40), index=True)
    target_id: Mapped[str] = mapped_column(String(36), index=True)
    role: Mapped[str] = mapped_column(String(40), default="relates_to", index=True)
    # user | ai_resolved | inferred | migrated
    origin: Mapped[str] = mapped_column(String(20), default="ai_resolved")
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)

    __table_args__ = (
        UniqueConstraint(
            "source_type", "source_id", "target_type", "target_id", "role",
            name="uq_context_links_edge",
        ),
        Index("ix_context_links_source", "source_type", "source_id"),
        Index("ix_context_links_target", "target_type", "target_id"),
    )


class ActionRecord(Base):
    __tablename__ = "action_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    interaction_id: Mapped[str] = mapped_column(ForeignKey("interactions.id"), index=True)
    kind: Mapped[str] = mapped_column(String(50), index=True)
    status: Mapped[str] = mapped_column(String(30), index=True)
    confidence: Mapped[float] = mapped_column(Float)
    entity_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    inverse_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    undone_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)


class UsageRecord(Base):
    __tablename__ = "usage_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    interaction_id: Mapped[str | None] = mapped_column(
        ForeignKey("interactions.id"), nullable=True, index=True
    )
    provider: Mapped[str] = mapped_column(String(50), index=True)
    model: Mapped[str] = mapped_column(String(100), index=True)
    capability: Mapped[str] = mapped_column(String(40), index=True)
    input_tokens: Mapped[int | None] = mapped_column(nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(nullable=True)
    cached_tokens: Mapped[int | None] = mapped_column(nullable=True)
    thinking_tokens: Mapped[int | None] = mapped_column(nullable=True)
    audio_input_seconds: Mapped[float | None] = mapped_column(nullable=True)
    audio_output_seconds: Mapped[float | None] = mapped_column(nullable=True)
    estimated_cost_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    raw_usage: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime, default=utc_now, index=True
    )

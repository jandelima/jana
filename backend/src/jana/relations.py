"""Arestas de contexto entre registros e entidades.

Este módulo concentra o que antes eram três chaves estrangeiras anuláveis em
``progress_entries``. A mudança não é de estilo: com colunas dedicadas, um
relato só podia pertencer a um contexto, e a seção 6.11 da especificação exige
o contrário — uma entrada pode estar simultaneamente ligada a uma tarefa, a um
projeto, a um objetivo e a um evento.

Como o alvo é polimórfico e o SQLite não impõe integridade referencial sobre ele,
a validação acontece aqui, contra ``LINKABLE``. Nada escreve uma aresta sem
passar por ``link``.
"""

from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from jana.models import CalendarEvent, ContextLink, Objective, Project, Task

# Registro dos tipos que podem ser alvo de uma aresta. As chaves são os
# `__tablename__`, para coincidir com `ActionRecord.entity_type` e evitar um
# segundo vocabulário de tipos dentro do sistema.
LINKABLE: dict[str, type] = {
    "tasks": Task,
    "projects": Project,
    "objectives": Objective,
    "calendar_events": CalendarEvent,
}

# Papéis reconhecidos. `progress_of` é o que a migração aplica ao histórico
# existente; os demais preparam decisões, bloqueios e caminhos descartados.
ROLES = frozenset({"progress_of", "decision_for", "blocks", "relates_to"})

ORIGINS = frozenset({"user", "ai_resolved", "inferred", "migrated"})


def type_of(entity: Any) -> str:
    return entity.__tablename__


def link(
    session: Session,
    *,
    source_type: str,
    source_id: str,
    target: Any,
    role: str = "relates_to",
    origin: str = "ai_resolved",
    rationale: str | None = None,
    confidence: float = 1.0,
) -> ContextLink | None:
    """Cria uma aresta, ignorando alvos desconhecidos e duplicatas.

    Devolve ``None`` quando o alvo não é vinculável ou quando a aresta já existe,
    para que o chamador não precise tratar corrida nem repetição.
    """
    target_type = type_of(target)
    if target_type not in LINKABLE or role not in ROLES or origin not in ORIGINS:
        return None

    existing = session.scalar(
        select(ContextLink).where(
            ContextLink.source_type == source_type,
            ContextLink.source_id == source_id,
            ContextLink.target_type == target_type,
            ContextLink.target_id == target.id,
            ContextLink.role == role,
        )
    )
    if existing:
        return existing

    edge = ContextLink(
        source_type=source_type,
        source_id=source_id,
        target_type=target_type,
        target_id=target.id,
        role=role,
        origin=origin,
        rationale=rationale,
        confidence=confidence,
    )
    session.add(edge)
    session.flush()
    return edge


def links_for_sources(
    session: Session, source_type: str, source_ids: list[str]
) -> dict[str, list[ContextLink]]:
    """Arestas agrupadas por origem, em uma consulta — evita N+1 nas listagens."""
    if not source_ids:
        return {}
    edges = session.scalars(
        select(ContextLink).where(
            ContextLink.source_type == source_type,
            ContextLink.source_id.in_(source_ids),
        )
    ).all()
    grouped: dict[str, list[ContextLink]] = {}
    for edge in edges:
        grouped.setdefault(edge.source_id, []).append(edge)
    return grouped


def sources_for_target(
    session: Session, target: Any, *, source_type: str | None = None
) -> list[ContextLink]:
    """Tudo que aponta para uma entidade — a linha temporal da seção 6.9."""
    query = select(ContextLink).where(
        ContextLink.target_type == type_of(target),
        ContextLink.target_id == target.id,
    )
    if source_type:
        query = query.where(ContextLink.source_type == source_type)
    return list(session.scalars(query.order_by(ContextLink.created_at.desc())))


def detach(session: Session, source_type: str, source_id: str) -> None:
    """Remove as arestas de um registro que deixou de existir.

    Necessário porque o alvo polimórfico não tem ``ON DELETE CASCADE``: sem esta
    limpeza, desfazer a criação de um progresso deixaria arestas órfãs.
    """
    session.execute(
        delete(ContextLink).where(
            ContextLink.source_type == source_type,
            ContextLink.source_id == source_id,
        )
    )

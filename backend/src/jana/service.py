import json
import unicodedata
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from jana.interpreter import Interpreter
from jana.models import (
    ActionRecord,
    CalendarEvent,
    CalendarEventOverride,
    Interaction,
    Objective,
    ProgressEntry,
    Project,
    Task,
    UsageRecord,
    utc_now,
)
from jana.recurrence import describe, expand
from jana.relations import detach, link, links_for_sources
from jana.schemas import (
    AppliedAction,
    ContextRef,
    EventSummary,
    InteractionResponse,
    ProgressSummary,
    ProposedAction,
)
from jana.timeconv import (
    CIVIL_TIME_FIELDS,
    DEFAULT_TIMEZONE_NAME,
    ensure_utc,
    to_default_timezone,
)

ENTITY_MODELS = {
    "tasks": Task,
    "calendar_events": CalendarEvent,
    "projects": Project,
    "objectives": Objective,
    "progress_entries": ProgressEntry,
}

ALLOWED_STATUSES = {
    Task: {"pending", "in_progress", "waiting", "completed", "cancelled", "archived"},
    CalendarEvent: {"scheduled", "completed", "cancelled", "archived"},
    Project: {"active", "paused", "completed", "cancelled", "archived"},
    Objective: {"active", "paused", "achieved", "abandoned", "archived"},
}


def _normalized(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return " ".join(value.casefold().split())


class InteractionService:
    def __init__(self, interpreter: Interpreter) -> None:
        self._interpreter = interpreter

    def handle(self, session: Session, text: str, modality: str) -> InteractionResponse:
        interaction = Interaction(original_text=text, modality=modality)
        session.add(interaction)
        session.commit()

        try:
            result = self._interpreter.interpret(text, self._build_context(session))
            actions = [
                self._apply_action(session, interaction.id, action)
                for action in result.plan.actions
            ]
            actions.extend(self._record_discarded(session, interaction.id, result.plan.discarded))
            interaction.response_text = self._compose_reply(result.plan, actions)
            interaction.status = "completed"
            interaction.completed_at = utc_now()
            self._record_usage(session, interaction.id, result.provider, result.model, result.usage)
            session.commit()
        except Exception:
            session.rollback()
            interaction = session.get(Interaction, interaction.id)
            if interaction:
                interaction.status = "failed"
                session.commit()
            raise

        return InteractionResponse(
            id=interaction.id,
            original_text=interaction.original_text,
            response_text=interaction.response_text or "",
            status=interaction.status,
            created_at=interaction.created_at,
            actions=[self.action_schema(action) for action in actions],
            open_view=result.plan.open_view,
        )

    @staticmethod
    def _compose_reply(plan, actions: list[ActionRecord]) -> str:
        """Impede que a resposta afirme algo que o backend não conseguiu aplicar."""
        reply = (plan.reply or "").strip()
        pending = sorted({action.error for action in actions if action.status == "needs_input"})
        if not pending:
            return reply or "Certo."
        question = (plan.clarification_question or "").strip()
        addition = question or f"Ainda não registrei: faltou {'; '.join(pending)}."
        if addition.casefold() in reply.casefold():
            return reply
        return f"{reply} {addition}".strip()

    @staticmethod
    def _record_discarded(
        session: Session, interaction_id: str, discarded: list[str]
    ) -> list[ActionRecord]:
        """Mantém rastreável o que o modelo propôs e o backend não conseguiu ler."""
        records = []
        for reason in discarded:
            record = ActionRecord(
                interaction_id=interaction_id,
                kind="invalid_action",
                status="failed",
                confidence=0.0,
                payload={"reason": reason},
                error="Não consegui interpretar essa ação.",
            )
            session.add(record)
            records.append(record)
        if records:
            session.flush()
        return records

    def confirm(self, session: Session, action_id: str) -> ActionRecord:
        record = session.get(ActionRecord, action_id)
        if record and record.status == "needs_input":
            raise ValueError(f"Antes de confirmar, falta {record.error or 'um dado essencial'}.")
        if not record or record.status != "proposed":
            raise ValueError("A proposta não existe ou não está aguardando confirmação.")
        action = ProposedAction.model_validate(record.payload).model_copy(
            update={"requires_confirmation": False}
        )
        record.payload = action.model_dump(mode="json")
        record.confirmed_at = utc_now()
        self._execute_action(session, record, action)
        session.commit()
        return record

    def undo(self, session: Session, action_id: str) -> ActionRecord:
        record = session.get(ActionRecord, action_id)
        if not record or record.status not in {"applied", "deduplicated"}:
            raise ValueError("Essa ação não pode ser desfeita.")
        if record.status == "deduplicated":
            record.status = "undone"
            record.undone_at = utc_now()
            session.commit()
            return record
        entity = self._get_record_entity(session, record)
        inverse = record.inverse_payload or {}
        if not entity:
            raise ValueError("A entidade alterada não foi encontrada.")
        if inverse.get("operation") == "archive":
            entity.status = inverse["status"]
        elif inverse.get("operation") == "delete":
            # O alvo das arestas é polimórfico, então não há ON DELETE CASCADE:
            # sem esta limpeza, desfazer deixaria arestas apontando para o vazio.
            detach(session, entity.__tablename__, entity.id)
            session.delete(entity)
        elif inverse.get("operation") == "restore":
            for key, value in inverse.get("values", {}).items():
                if hasattr(entity, key):
                    setattr(entity, key, self._coerce_datetime(key, value))
        else:
            raise ValueError("Essa ação ainda não possui reversão segura.")
        if hasattr(entity, "updated_at"):
            entity.updated_at = utc_now()
        record.status = "undone"
        record.undone_at = utc_now()
        session.commit()
        return record

    def update_entity(
        self, session: Session, entity_type: str, entity_id: str, values: dict[str, Any]
    ) -> ActionRecord:
        model = ENTITY_MODELS.get(entity_type)
        entity = session.get(model, entity_id) if model else None
        if not entity:
            raise LookupError("Item não encontrado.")
        allowed = {
            "tasks": {"title", "description", "status", "due_at", "scheduled_for"},
            "calendar_events": {"title", "description", "status", "starts_at", "ends_at"},
            "projects": {"title", "name", "description", "status"},
            "objectives": {"title", "description", "status"},
        }.get(entity_type, set())
        values = {key: value for key, value in values.items() if key in allowed}
        if entity_type == "projects" and "title" in values:
            values["name"] = values.pop("title")
        if "status" in values and values["status"] not in ALLOWED_STATUSES.get(type(entity), set()):
            raise ValueError("Estado inválido para este tipo de item.")
        inverse = {key: self._json_value(getattr(entity, key)) for key in values}
        interaction = Interaction(
            original_text="Alteração realizada pela interface.",
            response_text="Alteração salva.",
            status="completed",
            completed_at=utc_now(),
        )
        session.add(interaction)
        session.flush()
        record = ActionRecord(
            interaction_id=interaction.id,
            kind=f"update_{entity_type}",
            status="applied",
            confidence=1,
            entity_type=entity_type,
            entity_id=entity_id,
            payload=values,
            inverse_payload={"operation": "restore", "values": inverse},
        )
        session.add(record)
        for key, value in values.items():
            setattr(entity, key, value)
        if hasattr(entity, "updated_at"):
            entity.updated_at = utc_now()
        session.commit()
        return record

    @staticmethod
    def agenda(
        session: Session, window_start: datetime, window_end: datetime
    ) -> list[EventSummary]:
        """A agenda da janela, com as séries recorrentes já expandidas.

        Séries não são materializadas no banco: a regra é expandida aqui e as
        sobrescritas são aplicadas por cima. Quem consome recebe ocorrências
        concretas e não precisa saber se o evento se repete.
        """
        events = list(session.scalars(select(CalendarEvent).limit(500)))
        overrides_by_event: dict[str, dict[datetime, CalendarEventOverride]] = {}
        for override in session.scalars(
            select(CalendarEventOverride).where(
                CalendarEventOverride.event_id.in_([event.id for event in events] or [""])
            )
        ):
            overrides_by_event.setdefault(override.event_id, {})[
                override.occurrence_start
            ] = override

        summaries: list[EventSummary] = []
        for event in events:
            for item in expand(
                series_id=event.id,
                rule=event.rrule,
                starts_at=event.starts_at,
                ends_at=event.ends_at,
                timezone_name=event.timezone,
                title=event.title,
                description=event.description,
                status=event.status,
                overrides=overrides_by_event.get(event.id),
                window_start=window_start,
                window_end=window_end,
            ):
                recurring = bool(event.rrule)
                summaries.append(
                    EventSummary(
                        id=(
                            f"{event.id}@{item.occurrence_start.isoformat()}"
                            if recurring
                            else event.id
                        ),
                        series_id=event.id,
                        occurrence_start=item.occurrence_start if recurring else None,
                        recurring=recurring,
                        overridden=item.overridden,
                        title=item.title,
                        description=item.description,
                        starts_at=item.starts_at,
                        ends_at=item.ends_at,
                        recurrence=event.recurrence,
                        rrule=event.rrule,
                        status=item.status,
                        created_at=event.created_at,
                    )
                )
        return sorted(summaries, key=lambda item: item.starts_at)

    def cancel_occurrence(
        self, session: Session, event_id: str, occurrence_start: datetime
    ) -> ActionRecord:
        """Cancela uma única data sem tocar na regra — o ``EXDATE`` do RFC 5545."""
        event = session.get(CalendarEvent, event_id)
        if not event:
            raise LookupError("Compromisso não encontrado.")
        if not event.rrule:
            raise ValueError("Este compromisso não se repete; cancele o evento em si.")

        override = session.scalar(
            select(CalendarEventOverride).where(
                CalendarEventOverride.event_id == event_id,
                CalendarEventOverride.occurrence_start == occurrence_start,
            )
        )
        if override:
            override.status = "cancelled"
        else:
            override = CalendarEventOverride(
                event_id=event_id, occurrence_start=occurrence_start, status="cancelled"
            )
            session.add(override)
        session.flush()

        interaction = Interaction(
            original_text="Cancelamento de uma ocorrência pela interface.",
            response_text="Ocorrência cancelada.",
            status="completed",
            completed_at=utc_now(),
        )
        session.add(interaction)
        session.flush()
        record = ActionRecord(
            interaction_id=interaction.id,
            kind="cancel_occurrence",
            status="applied",
            confidence=1,
            entity_type="calendar_event_overrides",
            entity_id=override.id,
            payload={
                "event_id": event_id,
                "occurrence_start": occurrence_start.isoformat(),
            },
            inverse_payload={"operation": "delete"},
        )
        session.add(record)
        session.commit()
        return record

    def _build_context(self, session: Session) -> str:
        tasks = session.scalars(
            select(Task)
            .where(Task.status.in_(["pending", "in_progress", "waiting"]))
            .order_by(Task.updated_at.desc())
            .limit(30)
        ).all()
        projects = session.scalars(
            select(Project)
            .where(Project.status == "active")
            .order_by(Project.updated_at.desc())
            .limit(15)
        ).all()
        objectives = session.scalars(
            select(Objective)
            .where(Objective.status == "active")
            .order_by(Objective.updated_at.desc())
            .limit(15)
        ).all()
        events = session.scalars(
            select(CalendarEvent)
            .where(CalendarEvent.status == "scheduled")
            .order_by(CalendarEvent.starts_at.asc())
            .limit(30)
        ).all()
        interactions = session.scalars(
            select(Interaction).order_by(Interaction.created_at.desc()).limit(12)
        ).all()
        pending = session.scalars(
            select(ActionRecord)
            .where(ActionRecord.status == "proposed")
            .order_by(ActionRecord.created_at.desc())
            .limit(10)
        ).all()
        context = {
            "active_tasks": [
                {"id": item.id, "title": item.title, "status": item.status, "due_at": item.due_at}
                for item in tasks
            ],
            "active_projects": [
                {"id": item.id, "name": item.name, "status": item.status} for item in projects
            ],
            "active_objectives": [
                {"id": item.id, "title": item.title, "status": item.status} for item in objectives
            ],
            "upcoming_events": [
                {
                    "id": item.id,
                    "title": item.title,
                    "starts_at": item.starts_at,
                    "status": item.status,
                }
                for item in events
            ],
            "recent_conversation": [
                {"id": item.id, "user": item.original_text, "jana": item.response_text}
                for item in reversed(interactions)
            ],
            "pending_actions": [
                {"id": item.id, "kind": item.kind, "payload": item.payload} for item in pending
            ],
            "current_datetime": utc_now(),
            "timezone": "America/Sao_Paulo",
        }
        return json.dumps(context, ensure_ascii=False, default=str)

    def _apply_action(
        self, session: Session, interaction_id: str, action: ProposedAction
    ) -> ActionRecord:
        missing = action.missing_fields()
        record = ActionRecord(
            interaction_id=interaction_id,
            kind=action.kind,
            status="proposed" if action.requires_confirmation else "processing",
            confidence=action.confidence,
            payload=action.model_dump(mode="json"),
        )
        session.add(record)
        session.flush()
        if missing:
            # Faltou dado essencial. Isso é uma pendência de esclarecimento, não
            # um erro fatal: a interação segue viva e o usuário pode completar.
            record.status = "needs_input"
            record.error = action.missing_description()
            return record
        if action.requires_confirmation:
            return record
        if action.kind == "no_action":
            record.status = "ignored"
            return record
        if action.kind == "confirm_action":
            target = self._resolve_action(session, action)
            if not target:
                record.status = "failed"
                record.error = "Proposta pendente não encontrada."
                return record
            self.confirm(session, target.id)
            record.entity_type = target.entity_type
            record.entity_id = target.entity_id
            record.status = "applied"
            return record
        if action.kind == "undo_action":
            target = self._resolve_action(session, action, applied=True)
            if not target:
                record.status = "failed"
                record.error = "Ação reversível não encontrada."
                return record
            self.undo(session, target.id)
            record.entity_type = target.entity_type
            record.entity_id = target.entity_id
            record.status = "applied"
            return record
        self._execute_action(session, record, action)
        return record

    def _execute_action(
        self, session: Session, record: ActionRecord, action: ProposedAction
    ) -> None:
        entity = None
        progress_target = None
        if action.kind.startswith("create_"):
            duplicate = self._find_duplicate(session, action)
            if duplicate:
                record.status = "deduplicated"
                record.entity_type = duplicate.__tablename__
                record.entity_id = duplicate.id
                return
        if action.kind == "create_task":
            entity = Task(
                title=action.title or "Tarefa sem título",
                description=action.description,
                due_at=action.due_at,
                scheduled_for=action.scheduled_for,
            )
        elif action.kind == "create_event":
            rule = action.resolved_rrule()
            entity = CalendarEvent(
                title=action.title or "Evento sem título",
                description=action.description,
                starts_at=action.starts_at or datetime.now().astimezone(),
                ends_at=action.ends_at,
                timezone=DEFAULT_TIMEZONE_NAME,
                rrule=rule,
                # Derivada da regra, nunca copiada da fala do modelo: a
                # interface só pode mostrar aquilo que o backend cumpre.
                recurrence=describe(rule),
            )
        elif action.kind == "create_project":
            entity = Project(
                name=action.title or "Projeto sem nome", description=action.description
            )
        elif action.kind == "create_objective":
            entity = Objective(
                title=action.title or "Objetivo sem título", description=action.description
            )
        elif action.kind == "add_progress":
            progress_target = self._resolve_entity(session, action)
            entity = ProgressEntry(content=action.content or "")
        else:
            entity = self._resolve_entity(session, action)
            if not entity:
                record.status = "failed"
                record.error = "Não foi possível resolver a entidade mencionada."
                return
            changes = self._changes_for_action(action, entity)
            if not changes:
                record.status = "failed"
                record.error = "A ação não contém nenhuma alteração válida."
                return
            if "status" in changes and changes["status"] not in ALLOWED_STATUSES.get(
                type(entity), set()
            ):
                record.status = "failed"
                record.error = "O estado proposto não é válido para essa entidade."
                return
            previous = {key: self._json_value(getattr(entity, key)) for key in changes}
            for key, value in changes.items():
                setattr(entity, key, value)
            if hasattr(entity, "updated_at"):
                entity.updated_at = utc_now()
            record.inverse_payload = {"operation": "restore", "values": previous}

        if entity is not None:
            session.add(entity)
            session.flush()
            record.entity_type = entity.__tablename__
            record.entity_id = entity.id
            if progress_target is not None:
                # A procedência do vínculo é exigida pela seção 6.8: depois é
                # preciso poder responder por que a Jana ligou este relato aqui.
                link(
                    session,
                    source_type="progress_entries",
                    source_id=entity.id,
                    target=progress_target,
                    role="progress_of",
                    origin="ai_resolved",
                    rationale=(
                        f"Resolvido por identificador ({action.target_id})."
                        if action.target_id
                        else f"Resolvido por nome a partir de “{action.target_hint}”."
                    ),
                    confidence=action.confidence,
                )
            if action.kind.startswith("create_") or action.kind == "add_progress":
                if isinstance(entity, ProgressEntry):
                    record.inverse_payload = {"operation": "delete"}
                else:
                    archive_status = (
                        "cancelled" if isinstance(entity, CalendarEvent) else "archived"
                    )
                    record.inverse_payload = {"operation": "archive", "status": archive_status}
        record.status = "applied"

    def _resolve_entity(self, session: Session, action: ProposedAction):
        candidates: list[Any] = []
        kinds = {
            "task": [Task],
            "event": [CalendarEvent],
            "project": [Project],
            "objective": [Objective],
            "progress": [Task, Project, Objective],
        }
        noun = action.kind.split("_", 1)[-1]
        models = kinds.get(noun, [Task, CalendarEvent, Project, Objective])
        if action.target_id:
            for model in models:
                entity = session.get(model, action.target_id)
                if entity:
                    return entity
        hint = _normalized(action.target_hint or "")
        if not hint:
            return None
        for model in models:
            for entity in session.scalars(select(model)).all():
                label = getattr(entity, "title", getattr(entity, "name", ""))
                if hint in _normalized(label) or _normalized(label) in hint:
                    candidates.append(entity)
        return candidates[0] if len(candidates) == 1 else None

    def _resolve_action(
        self, session: Session, action: ProposedAction, applied: bool = False
    ) -> ActionRecord | None:
        if action.target_id:
            target = session.get(ActionRecord, action.target_id)
            if target:
                return target
        statuses = ["applied", "deduplicated"] if applied else ["proposed"]
        return session.scalar(
            select(ActionRecord)
            .where(ActionRecord.status.in_(statuses), ActionRecord.id != action.target_id)
            .order_by(ActionRecord.created_at.desc())
        )

    def _find_duplicate(self, session: Session, action: ProposedAction):
        mapping = {
            "create_task": (Task, "title", ["pending", "in_progress", "waiting"]),
            "create_project": (Project, "name", ["active", "paused"]),
            "create_objective": (Objective, "title", ["active", "paused"]),
        }
        config = mapping.get(action.kind)
        if not config or not action.title:
            return None
        model, field, statuses = config
        for entity in session.scalars(select(model).where(model.status.in_(statuses))).all():
            if _normalized(getattr(entity, field)) == _normalized(action.title):
                return entity
        return None

    @staticmethod
    def _changes_for_action(action: ProposedAction, entity: Any) -> dict[str, Any]:
        if action.kind == "complete_task":
            return {"status": "completed"}
        if action.kind == "cancel_event":
            return {"status": "cancelled"}
        if action.kind.startswith("archive_"):
            return {"status": "archived"}
        values = {
            "description": action.description,
            "status": action.status,
            "due_at": action.due_at,
            "scheduled_for": action.scheduled_for,
            "starts_at": action.starts_at,
            "ends_at": action.ends_at,
        }
        if isinstance(entity, CalendarEvent):
            rule = action.resolved_rrule()
            if rule:
                values["rrule"] = rule
                values["recurrence"] = describe(rule)
        if action.title is not None:
            values["name" if isinstance(entity, Project) else "title"] = action.title
        return {
            key: value
            for key, value in values.items()
            if value is not None and hasattr(entity, key)
        }

    @staticmethod
    def _get_record_entity(session: Session, record: ActionRecord):
        model = ENTITY_MODELS.get(record.entity_type or "")
        return session.get(model, record.entity_id) if model and record.entity_id else None

    @staticmethod
    def _json_value(value: Any) -> Any:
        return value.isoformat() if isinstance(value, datetime) else value

    @staticmethod
    def _coerce_datetime(key: str, value: Any) -> Any:
        """Reconstrói um datetime gravado em ``inverse_payload`` para desfazer a ação.

        Registros anteriores à normalização de fuso guardaram ISO sem
        deslocamento. Um valor ingênuo aqui é sempre relido como a base em que
        foi escrito: hora civil para campos de agenda e prazo, UTC para os
        carimbos de auditoria. Sem isso, desfazer uma ação antiga gravaria a hora
        errada — ou seria rejeitado pela persistência, que exige fuso.
        """
        if value is None or not isinstance(value, str) or not key.endswith(("_at", "_for")):
            return value
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo:
            return parsed
        return (
            to_default_timezone(parsed) if key in CIVIL_TIME_FIELDS else ensure_utc(parsed)
        )

    def _record_usage(
        self, session: Session, interaction_id: str, provider: str, model: str, usage: dict
    ) -> None:
        def value(*keys: str) -> int | None:
            for key in keys:
                if usage.get(key) is not None:
                    return int(usage[key])
            return None

        session.add(
            UsageRecord(
                interaction_id=interaction_id,
                provider=provider,
                model=model,
                capability="reasoning",
                input_tokens=value("total_input_tokens", "prompt_token_count"),
                output_tokens=value("total_output_tokens", "candidates_token_count"),
                cached_tokens=value("total_cached_tokens", "cached_content_token_count"),
                thinking_tokens=value("total_thought_tokens", "thoughts_token_count"),
                raw_usage=usage,
            )
        )

    @staticmethod
    def progress_schema(session: Session, entries: list[ProgressEntry]) -> list[ProgressSummary]:
        """Monta os relatos com seus contextos numa consulta só, sem N+1."""
        grouped = links_for_sources(session, "progress_entries", [item.id for item in entries])
        return [
            ProgressSummary(
                id=entry.id,
                content=entry.content,
                kind=entry.kind,
                created_at=entry.created_at,
                contexts=[
                    ContextRef(
                        type=edge.target_type,
                        id=edge.target_id,
                        role=edge.role,
                        origin=edge.origin,
                        rationale=edge.rationale,
                        confidence=edge.confidence,
                    )
                    for edge in grouped.get(entry.id, [])
                ],
            )
            for entry in entries
        ]

    @staticmethod
    def action_schema(action: ActionRecord) -> AppliedAction:
        return AppliedAction(
            id=action.id,
            kind=action.kind,
            status=action.status,
            confidence=action.confidence,
            entity_type=action.entity_type,
            entity_id=action.entity_id,
            payload=action.payload,
            reversible=action.inverse_payload is not None or action.status == "deduplicated",
            error=action.error,
        )

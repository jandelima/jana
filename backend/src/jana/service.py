import json
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from jana.interpreter import Interpreter
from jana.models import (
    ActionRecord,
    CalendarEvent,
    Interaction,
    Objective,
    ProgressEntry,
    Project,
    Task,
    UsageRecord,
    utc_now,
)
from jana.schemas import AppliedAction, InteractionResponse, ProposedAction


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
            interaction.response_text = result.plan.reply
            interaction.status = "completed"
            interaction.completed_at = utc_now()
            self._record_usage(session, interaction.id, result.provider, result.model, result.usage)
            session.commit()
        except Exception:
            interaction.status = "failed"
            session.commit()
            raise

        return InteractionResponse(
            id=interaction.id,
            original_text=interaction.original_text,
            response_text=interaction.response_text or "",
            status=interaction.status,
            created_at=interaction.created_at,
            actions=[self._action_schema(action) for action in actions],
        )

    def _build_context(self, session: Session) -> str:
        tasks = session.scalars(
            select(Task)
            .where(Task.status.in_(["pending", "in_progress", "waiting"]))
            .order_by(Task.updated_at.desc())
            .limit(20)
        ).all()
        projects = session.scalars(
            select(Project)
            .where(Project.status == "active")
            .order_by(Project.updated_at.desc())
            .limit(10)
        ).all()
        context = {
            "active_tasks": [
                {"id": task.id, "title": task.title, "status": task.status, "due_at": task.due_at}
                for task in tasks
            ],
            "active_projects": [
                {"id": project.id, "name": project.name, "status": project.status}
                for project in projects
            ],
            "current_datetime": utc_now(),
            "timezone": "America/Sao_Paulo",
        }
        return json.dumps(context, ensure_ascii=False, default=str)

    def _apply_action(
        self, session: Session, interaction_id: str, action: ProposedAction
    ) -> ActionRecord:
        payload = action.model_dump(mode="json")
        record = ActionRecord(
            interaction_id=interaction_id,
            kind=action.kind,
            status="proposed" if action.requires_confirmation else "applied",
            confidence=action.confidence,
            payload=payload,
        )
        session.add(record)

        if action.requires_confirmation or action.kind == "no_action":
            if action.kind == "no_action":
                record.status = "ignored"
            session.flush()
            return record

        entity = None
        if action.kind == "create_task":
            entity = Task(
                title=action.title or "Tarefa sem título",
                description=action.description,
                due_at=action.due_at,
                scheduled_for=action.scheduled_for,
            )
        elif action.kind == "create_event":
            entity = CalendarEvent(
                title=action.title or "Evento sem título",
                description=action.description,
                starts_at=action.starts_at or datetime.now().astimezone(),
                ends_at=action.ends_at,
                recurrence=action.recurrence,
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
            entity = ProgressEntry(content=action.content or "")

        if entity is not None:
            session.add(entity)
            session.flush()
            record.entity_type = entity.__tablename__
            record.entity_id = entity.id
        session.flush()
        return record

    def _record_usage(
        self,
        session: Session,
        interaction_id: str,
        provider: str,
        model: str,
        usage: dict,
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
    def _action_schema(action: ActionRecord) -> AppliedAction:
        return AppliedAction(
            id=action.id,
            kind=action.kind,
            status=action.status,
            confidence=action.confidence,
            entity_type=action.entity_type,
            entity_id=action.entity_id,
            payload=action.payload,
        )

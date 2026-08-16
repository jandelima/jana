from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

ActionKind = Literal[
    "create_task",
    "create_event",
    "create_project",
    "create_objective",
    "add_progress",
    "no_action",
]


class ProposedAction(BaseModel):
    kind: ActionKind
    title: str | None = None
    description: str | None = None
    content: str | None = None
    due_at: datetime | None = None
    scheduled_for: datetime | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    recurrence: str | None = None
    target_hint: str | None = None
    confidence: float = Field(ge=0, le=1)
    requires_confirmation: bool = False

    @model_validator(mode="after")
    def validate_required_fields(self) -> "ProposedAction":
        if self.kind in {"create_task", "create_project", "create_objective"} and not self.title:
            raise ValueError(f"title is required for {self.kind}")
        if self.kind == "create_event" and (not self.title or not self.starts_at):
            raise ValueError("title and starts_at are required for create_event")
        if self.kind == "add_progress" and not self.content:
            raise ValueError("content is required for add_progress")
        return self


class InterpretationPlan(BaseModel):
    reply: str
    summary: str
    confidence: float = Field(ge=0, le=1)
    clarification_question: str | None = None
    actions: list[ProposedAction] = Field(default_factory=list)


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


class InteractionResponse(BaseModel):
    id: str
    original_text: str
    response_text: str
    status: str
    created_at: datetime
    actions: list[AppliedAction]


class InteractionSummary(BaseModel):
    id: str
    original_text: str
    response_text: str | None
    status: str
    created_at: datetime


class TaskSummary(BaseModel):
    id: str
    title: str
    description: str | None
    status: str
    due_at: datetime | None
    scheduled_for: datetime | None
    created_at: datetime


class AuthStatus(BaseModel):
    configured: bool
    authenticated: bool


class PasswordInput(BaseModel):
    password: str = Field(min_length=8, max_length=200)

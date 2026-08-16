from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from jana import auth
from jana.config import Settings
from jana.models import Interaction, Task
from jana.schemas import (
    AuthStatus,
    InteractionCreate,
    InteractionResponse,
    InteractionSummary,
    PasswordInput,
    TaskSummary,
)
from jana.service import InteractionService


def create_api_router(get_session, settings: Settings, service: InteractionService) -> APIRouter:
    router = APIRouter(prefix="/api")
    require_auth = auth.auth_dependency(get_session)

    @router.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @router.get("/auth/status", response_model=AuthStatus)
    def auth_status(
        token: str | None = Cookie(default=None, alias=auth.SESSION_COOKIE),
        session: Session = Depends(get_session),
    ) -> AuthStatus:
        return AuthStatus(
            configured=auth.is_configured(session),
            authenticated=auth.is_authenticated(session, token),
        )

    @router.post("/auth/setup", status_code=status.HTTP_204_NO_CONTENT)
    def setup(
        body: PasswordInput,
        response: Response,
        session: Session = Depends(get_session),
    ) -> None:
        auth.configure_password(session, body.password)
        auth.create_auth_session(session, settings, response)

    @router.post("/auth/login", status_code=status.HTTP_204_NO_CONTENT)
    def login(
        body: PasswordInput,
        response: Response,
        session: Session = Depends(get_session),
    ) -> None:
        if not auth.verify_password(session, body.password):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Senha incorreta.")
        auth.create_auth_session(session, settings, response)

    @router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
    def logout(
        response: Response,
        token: str | None = Cookie(default=None, alias=auth.SESSION_COOKIE),
        session: Session = Depends(get_session),
    ) -> None:
        auth.delete_auth_session(session, token, response)

    @router.post(
        "/interactions",
        response_model=InteractionResponse,
        dependencies=[Depends(require_auth)],
    )
    def create_interaction(
        body: InteractionCreate,
        session: Session = Depends(get_session),
    ) -> InteractionResponse:
        try:
            return service.handle(session, body.text, body.modality)
        except RuntimeError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
            ) from exc

    @router.get(
        "/interactions",
        response_model=list[InteractionSummary],
        dependencies=[Depends(require_auth)],
    )
    def list_interactions(session: Session = Depends(get_session)) -> list[InteractionSummary]:
        interactions = session.scalars(
            select(Interaction).order_by(Interaction.created_at.desc()).limit(50)
        ).all()
        return [
            InteractionSummary(
                id=item.id,
                original_text=item.original_text,
                response_text=item.response_text,
                status=item.status,
                created_at=item.created_at,
            )
            for item in reversed(interactions)
        ]

    @router.get(
        "/tasks",
        response_model=list[TaskSummary],
        dependencies=[Depends(require_auth)],
    )
    def list_tasks(session: Session = Depends(get_session)) -> list[TaskSummary]:
        tasks = session.scalars(select(Task).order_by(Task.created_at.desc()).limit(100)).all()
        return [
            TaskSummary(
                id=task.id,
                title=task.title,
                description=task.description,
                status=task.status,
                due_at=task.due_at,
                scheduled_for=task.scheduled_for,
                created_at=task.created_at,
            )
            for task in tasks
        ]

    return router

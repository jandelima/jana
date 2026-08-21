from datetime import datetime, timedelta

from fastapi import (
    APIRouter,
    Cookie,
    Depends,
    File,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from jana import auth
from jana.config import Settings
from jana.models import (
    ActionRecord,
    Interaction,
    Objective,
    ProgressEntry,
    Project,
    Task,
    UsageRecord,
    utc_now,
)
from jana.schemas import (
    ActionMutationResponse,
    AuthStatus,
    EntityPatch,
    EventSummary,
    InteractionCreate,
    InteractionResponse,
    InteractionSummary,
    ObjectiveSummary,
    PasswordInput,
    ProgressSummary,
    ProjectSummary,
    TaskSummary,
)
from jana.service import InteractionService
from jana.timeconv import ensure_utc
from jana.voice import Synthesizer, Transcriber


def create_api_router(
    get_session,
    settings: Settings,
    service: InteractionService,
    transcriber: Transcriber,
    synthesizer: Synthesizer,
) -> APIRouter:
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

    @router.post(
        "/voice/interactions",
        response_model=InteractionResponse,
        dependencies=[Depends(require_auth)],
    )
    async def create_voice_interaction(
        audio: UploadFile = File(), session: Session = Depends(get_session)
    ) -> InteractionResponse:
        content = await audio.read(10_000_001)
        if len(content) > 10_000_000:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="A gravação excede o limite de 10 MB.",
            )
        try:
            transcription = await run_in_threadpool(
                transcriber.transcribe, content, audio.content_type
            )
            if not transcription.text:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Não consegui identificar fala nessa gravação.",
                )
            result = service.handle(session, transcription.text, "voice")
            session.add(
                UsageRecord(
                    interaction_id=result.id,
                    provider="google",
                    model=(
                        settings.google_stt_model
                        if settings.google_cloud_project
                        else settings.gemini_stt_model
                    ),
                    capability="transcription",
                    raw_usage=transcription.usage,
                )
            )
            session.commit()
            return result
        except HTTPException:
            raise
        except RuntimeError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
            ) from exc
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="O serviço de transcrição não respondeu corretamente.",
            ) from exc

    @router.post(
        "/interactions/{interaction_id}/speech",
        dependencies=[Depends(require_auth)],
    )
    def interaction_speech(
        interaction_id: str, session: Session = Depends(get_session)
    ) -> Response:
        interaction = session.get(Interaction, interaction_id)
        if not interaction or not interaction.response_text:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Resposta não encontrada."
            )
        try:
            result = synthesizer.synthesize(interaction.response_text)
        except RuntimeError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
            ) from exc
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="O serviço de voz não respondeu corretamente.",
            ) from exc
        session.add(
            UsageRecord(
                interaction_id=interaction.id,
                provider="google",
                model=settings.gemini_tts_model,
                capability="synthesis",
                raw_usage=result.usage,
            )
        )
        session.commit()
        return Response(content=result.audio, media_type=result.media_type)

    @router.get(
        "/interactions",
        response_model=list[InteractionSummary],
        dependencies=[Depends(require_auth)],
    )
    def list_interactions(session: Session = Depends(get_session)) -> list[InteractionSummary]:
        interactions = session.scalars(
            select(Interaction).order_by(Interaction.created_at.desc()).limit(50)
        ).all()
        actions = session.scalars(
            select(ActionRecord).where(
                ActionRecord.interaction_id.in_([item.id for item in interactions])
            )
        ).all()
        by_interaction: dict[str, list] = {}
        for action in actions:
            by_interaction.setdefault(action.interaction_id, []).append(
                service.action_schema(action)
            )
        return [
            InteractionSummary(
                id=item.id,
                original_text=item.original_text,
                response_text=item.response_text,
                status=item.status,
                created_at=item.created_at,
                actions=by_interaction.get(item.id, []),
            )
            for item in reversed(interactions)
        ]

    @router.get("/events", response_model=list[EventSummary], dependencies=[Depends(require_auth)])
    def list_events(
        days_back: int = Query(default=30, ge=0, le=365),
        days_ahead: int = Query(default=180, ge=1, le=730),
        session: Session = Depends(get_session),
    ) -> list[EventSummary]:
        """Ocorrências dentro de uma janela finita.

        A janela não é enfeite: uma regra sem data final gera infinitas datas, e
        expandir só o intervalo consultado é o que torna a recorrência viável.
        """
        now = utc_now()
        return service.agenda(
            session, now - timedelta(days=days_back), now + timedelta(days=days_ahead)
        )

    @router.post(
        "/events/{event_id}/occurrences/{occurrence_start}/cancel",
        response_model=ActionMutationResponse,
        dependencies=[Depends(require_auth)],
    )
    def cancel_occurrence(
        event_id: str, occurrence_start: datetime, session: Session = Depends(get_session)
    ) -> ActionMutationResponse:
        """Cancela uma data da série sem desfazer a regra."""
        try:
            action = service.cancel_occurrence(session, event_id, ensure_utc(occurrence_start))
        except LookupError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
            ) from exc
        return ActionMutationResponse(action=service.action_schema(action))

    @router.get(
        "/projects", response_model=list[ProjectSummary], dependencies=[Depends(require_auth)]
    )
    def list_projects(session: Session = Depends(get_session)) -> list[Project]:
        return list(session.scalars(select(Project).order_by(Project.updated_at.desc()).limit(250)))

    @router.get(
        "/objectives", response_model=list[ObjectiveSummary], dependencies=[Depends(require_auth)]
    )
    def list_objectives(session: Session = Depends(get_session)) -> list[Objective]:
        return list(
            session.scalars(select(Objective).order_by(Objective.updated_at.desc()).limit(250))
        )

    @router.get(
        "/progress", response_model=list[ProgressSummary], dependencies=[Depends(require_auth)]
    )
    def list_progress(session: Session = Depends(get_session)) -> list[ProgressSummary]:
        entries = list(
            session.scalars(
                select(ProgressEntry).order_by(ProgressEntry.created_at.desc()).limit(250)
            )
        )
        return service.progress_schema(session, entries)

    @router.patch(
        "/entities/{entity_type}/{entity_id}",
        response_model=ActionMutationResponse,
        dependencies=[Depends(require_auth)],
    )
    def patch_entity(
        entity_type: str,
        entity_id: str,
        body: EntityPatch,
        session: Session = Depends(get_session),
    ) -> ActionMutationResponse:
        try:
            action = service.update_entity(
                session, entity_type, entity_id, body.model_dump(exclude_unset=True)
            )
        except LookupError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
            ) from exc
        return ActionMutationResponse(action=service.action_schema(action))

    @router.post(
        "/actions/{action_id}/confirm",
        response_model=ActionMutationResponse,
        dependencies=[Depends(require_auth)],
    )
    def confirm_action(
        action_id: str, session: Session = Depends(get_session)
    ) -> ActionMutationResponse:
        try:
            action = service.confirm(session, action_id)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
        return ActionMutationResponse(action=service.action_schema(action))

    @router.post(
        "/actions/{action_id}/undo",
        response_model=ActionMutationResponse,
        dependencies=[Depends(require_auth)],
    )
    def undo_action(
        action_id: str, session: Session = Depends(get_session)
    ) -> ActionMutationResponse:
        try:
            action = service.undo(session, action_id)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
        return ActionMutationResponse(action=service.action_schema(action))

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

import asyncio
import json
from collections.abc import Callable
from contextlib import suppress
from threading import Event
from time import monotonic
from uuid import uuid4

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session, sessionmaker

from jana import auth
from jana.config import Settings
from jana.models import UsageRecord
from jana.service import InteractionService
from jana.voice import Synthesizer, Transcriber, _pcm_to_wav

MAX_AUDIO_BYTES = 10_000_000


def create_voice_session_router(
    factory: sessionmaker[Session],
    settings: Settings,
    service: InteractionService,
    transcriber: Transcriber,
    synthesizer: Synthesizer,
) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.websocket("/voice/session")
    async def voice_session(websocket: WebSocket) -> None:
        token = websocket.cookies.get(auth.SESSION_COOKIE)
        with factory() as session:
            authenticated = auth.is_authenticated(session, token)
        if not authenticated:
            await websocket.close(code=4401, reason="Autenticação necessária.")
            return

        await websocket.accept()
        session_id = str(uuid4())
        send_lock = asyncio.Lock()
        current_task: asyncio.Task | None = None
        cancelled = Event()
        audio = bytearray()
        sample_rate = 48_000
        turn_id = ""

        async def send_event(kind: str, **data) -> None:
            async with send_lock:
                await websocket.send_json({"type": kind, "session_id": session_id, **data})

        await send_event("session_ready")
        try:
            while True:
                message = await websocket.receive()
                if message.get("type") == "websocket.disconnect":
                    break
                if message.get("bytes") is not None:
                    chunk = message["bytes"]
                    if len(audio) + len(chunk) > MAX_AUDIO_BYTES:
                        await send_event("error", message="A fala excedeu o limite deste turno.")
                        audio.clear()
                    else:
                        audio.extend(chunk)
                    continue
                raw = message.get("text")
                if raw is None:
                    continue
                event = _parse_event(raw)
                kind = event.get("type")
                if kind == "start_turn":
                    if current_task and not current_task.done():
                        cancelled.set()
                        current_task.cancel()
                    cancelled = Event()
                    audio.clear()
                    sample_rate = min(96_000, max(8_000, int(event.get("sample_rate") or 48_000)))
                    turn_id = str(event.get("turn_id") or uuid4())
                    await send_event("turn_started", turn_id=turn_id)
                elif kind == "end_turn":
                    if not audio:
                        await send_event("error", turn_id=turn_id, message="Nenhum áudio recebido.")
                        continue
                    captured = bytes(audio)
                    audio.clear()
                    current_task = asyncio.create_task(
                        _process_turn(
                            captured,
                            sample_rate,
                            turn_id,
                            cancelled,
                            factory,
                            settings,
                            service,
                            transcriber,
                            synthesizer,
                            send_event,
                            websocket,
                            send_lock,
                        )
                    )
                elif kind == "interrupt":
                    cancelled.set()
                    if current_task and not current_task.done():
                        current_task.cancel()
                    await send_event("turn_interrupted", turn_id=turn_id)
        except WebSocketDisconnect:
            pass
        finally:
            cancelled.set()
            if current_task and not current_task.done():
                current_task.cancel()
                with suppress(asyncio.CancelledError):
                    await current_task

    return router


async def _process_turn(
    audio: bytes,
    sample_rate: int,
    turn_id: str,
    cancelled: Event,
    factory: sessionmaker[Session],
    settings: Settings,
    service: InteractionService,
    transcriber: Transcriber,
    synthesizer: Synthesizer,
    send_event: Callable,
    websocket: WebSocket,
    send_lock: asyncio.Lock,
) -> None:
    started = monotonic()
    try:
        await send_event("transcribing", turn_id=turn_id)
        wav = _pcm_to_wav(audio, sample_rate)
        transcription = await asyncio.to_thread(transcriber.transcribe, wav, "audio/wav")
        if cancelled.is_set():
            return
        if not transcription.text:
            await send_event("error", turn_id=turn_id, message="Não consegui identificar a fala.")
            return
        await send_event(
            "transcript_final",
            turn_id=turn_id,
            text=transcription.text,
            elapsed_ms=_elapsed(started),
        )
        await send_event("thinking", turn_id=turn_id)

        def run_core():
            with factory() as session:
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

        interaction = await asyncio.to_thread(run_core)
        if cancelled.is_set():
            return
        await send_event(
            "response_ready",
            turn_id=turn_id,
            interaction=interaction.model_dump(mode="json"),
            elapsed_ms=_elapsed(started),
        )
        await send_event("audio_start", turn_id=turn_id, sample_rate=24_000)
        await _stream_audio(synthesizer, interaction.response_text, cancelled, websocket, send_lock)
        if cancelled.is_set():
            return
        await send_event("audio_end", turn_id=turn_id)
        await send_event("turn_completed", turn_id=turn_id, elapsed_ms=_elapsed(started))
    except asyncio.CancelledError:
        cancelled.set()
        raise
    except Exception as exc:
        await send_event("error", turn_id=turn_id, message=_error_message(exc))


def _error_message(exc: Exception) -> str:
    """Preserva a causa real quando ela já foi explicada em português.

    Cota estourada e provedor instável são situações que o usuário precisa
    distinguir; escondê-las atrás de um texto genérico transformava qualquer
    falha de voz em mistério.
    """
    if isinstance(exc, RuntimeError) and str(exc):
        return str(exc)
    return "A voz da Jana encontrou um problema temporário."


async def _stream_audio(
    synthesizer: Synthesizer,
    text: str,
    cancelled: Event,
    websocket: WebSocket,
    send_lock: asyncio.Lock,
) -> None:
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[bytes | BaseException | None] = asyncio.Queue()

    def produce() -> None:
        try:
            for chunk in synthesizer.synthesize_stream(text, cancelled):
                if cancelled.is_set():
                    break
                loop.call_soon_threadsafe(queue.put_nowait, chunk)
        except BaseException as exc:
            loop.call_soon_threadsafe(queue.put_nowait, exc)
        finally:
            loop.call_soon_threadsafe(queue.put_nowait, None)

    producer = asyncio.create_task(asyncio.to_thread(produce))
    try:
        while True:
            item = await queue.get()
            if item is None:
                break
            if isinstance(item, BaseException):
                raise item
            async with send_lock:
                await websocket.send_bytes(item)
    except asyncio.CancelledError:
        cancelled.set()
        raise
    finally:
        if not cancelled.is_set():
            with suppress(asyncio.CancelledError):
                await producer


def _parse_event(raw: str) -> dict:
    try:
        value = json.loads(raw)
        return value if isinstance(value, dict) else {}
    except json.JSONDecodeError:
        return {}


def _elapsed(started: float) -> int:
    return round((monotonic() - started) * 1000)

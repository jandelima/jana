import base64
from types import SimpleNamespace

from fastapi.testclient import TestClient

from jana.config import Settings
from jana.main import create_app
from jana.schemas import InterpretationPlan
from jana.voice import (
    GeminiAudioTranscriber,
    SynthesisResult,
    TranscriptionResult,
    _pcm_to_wav,
)


class StubTranscriber:
    def transcribe(self, audio: bytes, content_type: str | None) -> TranscriptionResult:
        assert audio == b"audio-controlado"
        assert content_type == "audio/webm"
        return TranscriptionResult(text="Crie uma tarefa por voz.")


class StubSynthesizer:
    def synthesize(self, text: str) -> SynthesisResult:
        assert text == "Tarefa criada por voz."
        return SynthesisResult(audio=b"RIFF-audio-controlado", media_type="audio/wav")

    def synthesize_stream(self, text: str, cancelled=None):
        assert text == "Tarefa criada por voz."
        assert not cancelled.is_set()
        yield b"audio-1"
        yield b"audio-2"


class SessionTranscriber:
    def transcribe(self, audio: bytes, content_type: str | None) -> TranscriptionResult:
        assert audio.startswith(b"RIFF")
        assert content_type == "audio/wav"
        return TranscriptionResult(text="Oi, Jana.")


def test_gemini_transcriber_sends_inline_wav() -> None:
    transcriber = GeminiAudioTranscriber.__new__(GeminiAudioTranscriber)
    transcriber._model = "gemini-test"

    class Interactions:
        @staticmethod
        def create(**request):
            assert request["model"] == "gemini-test"
            audio = request["input"][1]
            assert audio["mime_type"] == "audio/wav"
            assert base64.b64decode(audio["data"]) == b"RIFF-audio"
            return SimpleNamespace(output_text="  fala transcrita  ", usage=None)

    transcriber._client = SimpleNamespace(interactions=Interactions())

    result = transcriber.transcribe(b"RIFF-audio", "audio/wav")

    assert result.text == "fala transcrita"


def test_pcm_is_wrapped_as_valid_wav() -> None:
    audio = _pcm_to_wav(b"\x00\x00" * 100, 24_000)

    assert audio.startswith(b"RIFF")
    assert audio[8:12] == b"WAVE"


def test_voice_uses_same_interaction_flow(app_factory) -> None:
    app = app_factory(
        InterpretationPlan(
            reply="Tarefa criada por voz.",
            summary="Criar tarefa",
            confidence=0.99,
            actions=[],
        ),
        transcriber=StubTranscriber(),
        synthesizer=StubSynthesizer(),
    )
    client = TestClient(app)
    assert client.post("/api/auth/setup", json={"password": "uma-senha-segura"}).status_code == 204

    response = client.post(
        "/api/voice/interactions",
        files={"audio": ("fala.webm", b"audio-controlado", "audio/webm")},
    )

    assert response.status_code == 200
    assert response.json()["original_text"] == "Crie uma tarefa por voz."
    assert response.json()["status"] == "completed"
    speech = client.post(f"/api/interactions/{response.json()['id']}/speech")
    assert speech.status_code == 200
    assert speech.headers["content-type"] == "audio/wav"
    assert speech.content == b"RIFF-audio-controlado"


def test_voice_session_streams_events_and_audio(app_factory) -> None:
    app = app_factory(
        InterpretationPlan(
            reply="Tarefa criada por voz.",
            summary="Responder saudação",
            confidence=0.99,
            actions=[],
        ),
        transcriber=SessionTranscriber(),
        synthesizer=StubSynthesizer(),
    )
    client = TestClient(app)
    client.post("/api/auth/setup", json={"password": "uma-senha-segura"})

    with client.websocket_connect("/api/voice/session") as websocket:
        assert websocket.receive_json()["type"] == "session_ready"
        websocket.send_json({"type": "start_turn", "turn_id": "turn-1", "sample_rate": 16_000})
        assert websocket.receive_json()["type"] == "turn_started"
        websocket.send_bytes(b"\x00\x00" * 320)
        websocket.send_json({"type": "end_turn", "turn_id": "turn-1"})

        assert websocket.receive_json()["type"] == "transcribing"
        assert websocket.receive_json()["type"] == "transcript_final"
        assert websocket.receive_json()["type"] == "thinking"
        response = websocket.receive_json()
        assert response["type"] == "response_ready"
        assert response["interaction"]["original_text"] == "Oi, Jana."
        assert websocket.receive_json()["type"] == "audio_start"
        assert websocket.receive_bytes() == b"audio-1"
        assert websocket.receive_bytes() == b"audio-2"
        assert websocket.receive_json()["type"] == "audio_end"
        completed = websocket.receive_json()
        assert completed["type"] == "turn_completed"
        assert completed["elapsed_ms"] >= 0


def test_voice_session_reports_the_real_cause(tmp_path) -> None:
    """Regressão: qualquer falha virava "problema temporário".

    Cota estourada e provedor instável precisam chegar ao usuário, senão a voz
    falha em silêncio e não há como saber o que fazer.
    """

    class FailingInterpreter:
        def interpret(self, text: str, context: str):
            raise RuntimeError("A cota da chave Gemini estourou.")

    app = create_app(
        settings=Settings(database_url=f"sqlite:///{tmp_path / 'voz.db'}", session_hours=1),
        interpreter=FailingInterpreter(),
        transcriber=SessionTranscriber(),
        synthesizer=StubSynthesizer(),
    )
    client = TestClient(app)
    client.post("/api/auth/setup", json={"password": "uma-senha-segura"})

    with client.websocket_connect("/api/voice/session") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "start_turn", "turn_id": "turn-3", "sample_rate": 16_000})
        websocket.receive_json()
        websocket.send_bytes(b"\x00\x00" * 320)
        websocket.send_json({"type": "end_turn", "turn_id": "turn-3"})

        websocket.receive_json()  # transcribing
        websocket.receive_json()  # transcript_final
        websocket.receive_json()  # thinking
        failure = websocket.receive_json()

    assert failure["type"] == "error"
    assert "cota" in failure["message"]


def test_voice_session_accepts_interrupt(app_factory) -> None:
    app = app_factory(
        InterpretationPlan(reply="Oi.", summary="Saudação", confidence=1, actions=[]),
        transcriber=SessionTranscriber(),
        synthesizer=StubSynthesizer(),
    )
    client = TestClient(app)
    client.post("/api/auth/setup", json={"password": "uma-senha-segura"})

    with client.websocket_connect("/api/voice/session") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "start_turn", "turn_id": "turn-2"})
        websocket.receive_json()
        websocket.send_json({"type": "interrupt", "turn_id": "turn-2"})
        assert websocket.receive_json()["type"] == "turn_interrupted"

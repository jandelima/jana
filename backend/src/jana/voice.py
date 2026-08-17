import base64
import io
import time
import wave
from collections.abc import Iterator
from dataclasses import dataclass, field
from threading import Event
from typing import Protocol

from google import genai
from google.cloud import speech_v2
from google.cloud.speech_v2.types import cloud_speech
from google.genai import types

from jana.provider_errors import friendly_message, is_retryable, retry_delay

# Esperar a janela de cota inteira no meio de uma conversa falada é pior do que
# dizer logo o que aconteceu.
MAX_RETRY_WAIT = 6.0
REQUEST_TIMEOUT_MS = 60_000


@dataclass(slots=True)
class TranscriptionResult:
    text: str
    usage: dict = field(default_factory=dict)


@dataclass(slots=True)
class SynthesisResult:
    audio: bytes
    media_type: str
    usage: dict = field(default_factory=dict)


class Transcriber(Protocol):
    def transcribe(self, audio: bytes, content_type: str | None) -> TranscriptionResult: ...


class Synthesizer(Protocol):
    def synthesize(self, text: str) -> SynthesisResult: ...

    def synthesize_stream(self, text: str, cancelled: Event | None = None) -> Iterator[bytes]: ...


class GoogleSpeechTranscriber:
    def __init__(self, project: str, model: str) -> None:
        self._client: speech_v2.SpeechClient | None = None
        self._project = project
        self._model = model

    def transcribe(self, audio: bytes, content_type: str | None) -> TranscriptionResult:
        del content_type
        if self._client is None:
            self._client = speech_v2.SpeechClient()
        config = cloud_speech.RecognitionConfig(
            auto_decoding_config=cloud_speech.AutoDetectDecodingConfig(),
            language_codes=["pt-BR"],
            model=self._model,
            features=cloud_speech.RecognitionFeatures(enable_automatic_punctuation=True),
        )
        request = cloud_speech.RecognizeRequest(
            recognizer=f"projects/{self._project}/locations/global/recognizers/_",
            config=config,
            content=audio,
        )
        response = self._client.recognize(request=request)
        text = " ".join(
            result.alternatives[0].transcript.strip()
            for result in response.results
            if result.alternatives and result.alternatives[0].transcript.strip()
        )
        return TranscriptionResult(text=text)


class GeminiAudioTranscriber:
    """Transcrição de gravações curtas para o fluxo de voz por turnos."""

    def __init__(self, api_key: str, model: str) -> None:
        self._client = genai.Client(
            api_key=api_key, http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS)
        )
        self._model = model

    def transcribe(self, audio: bytes, content_type: str | None) -> TranscriptionResult:
        try:
            return self._transcribe(audio, content_type)
        except Exception as exc:
            raise RuntimeError(friendly_message(exc, "de transcrição")) from exc

    def _transcribe(self, audio: bytes, content_type: str | None) -> TranscriptionResult:
        interaction = self._client.interactions.create(
            model=self._model,
            input=[
                {
                    "type": "text",
                    "text": (
                        "Transcreva fielmente esta fala em português brasileiro. "
                        "Retorne somente a transcrição, sem comentários, aspas ou marcação."
                    ),
                },
                {
                    "type": "audio",
                    "data": base64.b64encode(audio).decode("ascii"),
                    "mime_type": content_type or "audio/wav",
                },
            ],
        )
        usage = interaction.usage.model_dump(mode="json") if interaction.usage else {}
        return TranscriptionResult(text=interaction.output_text.strip(), usage=usage)


class GeminiSynthesizer:
    def __init__(self, api_key: str, model: str, voice: str) -> None:
        self._client = genai.Client(
            api_key=api_key, http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS)
        )
        self._model = model
        self._voice = voice

    def synthesize(self, text: str) -> SynthesisResult:
        audio = b"".join(self.synthesize_stream(text))
        if not audio:
            raise RuntimeError("O provedor de voz não retornou áudio.")
        return SynthesisResult(
            audio=_pcm_to_wav(audio, 24_000),
            media_type="audio/wav",
        )

    def synthesize_stream(self, text: str, cancelled: Event | None = None) -> Iterator[bytes]:
        for attempt in range(3):
            emitted = False
            try:
                stream = self._client.interactions.create(
                    model=self._model,
                    input=(
                        "Sintetize somente o texto delimitado abaixo em português brasileiro, "
                        "com naturalidade e clareza. Não leia estas instruções.\n\n"
                        f"<fala>{text}</fala>"
                    ),
                    response_format={"type": "audio"},
                    generation_config={"speech_config": [{"voice": self._voice}]},
                    stream=True,
                )
                for event in stream:
                    if cancelled and cancelled.is_set():
                        return
                    if getattr(event, "event_type", None) != "step.delta":
                        continue
                    delta = getattr(event, "delta", None)
                    if getattr(delta, "type", None) != "audio":
                        continue
                    data = getattr(delta, "data", None)
                    if not data:
                        continue
                    emitted = True
                    yield base64.b64decode(data) if isinstance(data, str) else data
                return
            except Exception as exc:
                # Depois de já ter emitido áudio não dá para recomeçar o turno:
                # o usuário ouviria a frase duplicada.
                if emitted or attempt == 2 or not is_retryable(exc):
                    raise RuntimeError(friendly_message(exc, "de voz")) from exc
                delay = retry_delay(exc, attempt)
                if delay > MAX_RETRY_WAIT:
                    raise RuntimeError(friendly_message(exc, "de voz")) from exc
                time.sleep(delay)


class MissingTranscriber:
    def transcribe(self, audio: bytes, content_type: str | None) -> TranscriptionResult:
        del audio, content_type
        raise RuntimeError("Configure JANA_GEMINI_API_KEY para transcrever sua voz.")


class MissingSynthesizer:
    def synthesize(self, text: str) -> SynthesisResult:
        del text
        raise RuntimeError("Configure JANA_GEMINI_API_KEY para ouvir a voz da Jana.")

    def synthesize_stream(self, text: str, cancelled: Event | None = None) -> Iterator[bytes]:
        del text, cancelled
        raise RuntimeError("Configure JANA_GEMINI_API_KEY para ouvir a voz da Jana.")


def _sample_rate(mime_type: str) -> int:
    for item in mime_type.split(";"):
        if item.strip().startswith("rate="):
            return int(item.split("=", 1)[1])
    return 24_000


def _pcm_to_wav(audio: bytes, sample_rate: int) -> bytes:
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(audio)
    return output.getvalue()

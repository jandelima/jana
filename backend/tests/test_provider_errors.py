"""O SDK tem duas hierarquias de exceção; capturar por classe silenciosamente
nunca disparava. Estes testes fixam a classificação por status."""

import httpx
import pytest
from google.genai._gaos.lib import compat_errors as compat

from jana.provider_errors import friendly_message, is_retryable, retry_delay, status_of


def _error(cls, status: int, message: str = "erro"):
    response = httpx.Response(status, request=httpx.Request("POST", "http://provider"))
    return cls(message, response=response, body=None)


def test_rate_limit_is_retryable() -> None:
    exc = _error(compat.RateLimitError, 429)

    assert status_of(exc) == 429
    assert is_retryable(exc)
    assert "cota" in friendly_message(exc)


def test_server_error_from_interactions_is_retryable() -> None:
    """Regressão: `except errors.ServerError` nunca pegava este erro."""
    exc = _error(compat.InternalServerError, 503)

    assert is_retryable(exc)
    assert "instável" in friendly_message(exc)


def test_bad_request_is_not_retryable() -> None:
    exc = _error(compat.BadRequestError, 400)

    assert not is_retryable(exc)


def test_ordinary_exception_is_not_retryable() -> None:
    assert not is_retryable(TypeError("erro de programação"))
    assert not is_retryable(ValueError("valor inválido"))


def test_provider_retry_window_is_honoured() -> None:
    exc = _error(compat.RateLimitError, 429, "Quota exceeded. Please retry in 25.69s.")

    assert retry_delay(exc, 0) == pytest.approx(26.19)


def test_delay_falls_back_to_backoff_without_hint() -> None:
    exc = _error(compat.InternalServerError, 503)

    assert retry_delay(exc, 0) == 1.5
    assert retry_delay(exc, 1) == 3.0


def test_message_names_the_failing_capability() -> None:
    exc = _error(compat.InternalServerError, 503)

    assert "de voz" in friendly_message(exc, "de voz")
    assert "de transcrição" in friendly_message(exc, "de transcrição")

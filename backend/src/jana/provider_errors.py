"""Classificação de erros dos provedores de IA.

O SDK do Gemini expõe duas hierarquias de exceção independentes: as classes de
`google.genai.errors` (ClientError/ServerError) e as classes usadas pela API de
Interactions (`RateLimitError`, `InternalServerError`, `APITimeoutError`...),
que não herdam das primeiras. Capturar por classe faz o tratamento parecer
correto e nunca disparar; classificar pelo status HTTP é estável entre as duas.
"""

import re

from google.genai import errors

RETRYABLE_STATUSES = {408, 429, 500, 502, 503, 504}
TRANSIENT_NAMES = {"APITimeoutError", "APIConnectionError"}
_RETRY_HINT = re.compile(r"retry in ([\d.]+)s", re.IGNORECASE)


def status_of(exc: Exception) -> int | None:
    for attribute in ("status_code", "code"):
        value = getattr(exc, attribute, None)
        if isinstance(value, int):
            return value
    return None


def is_retryable(exc: Exception) -> bool:
    if isinstance(exc, errors.ServerError):
        return True
    if type(exc).__name__ in TRANSIENT_NAMES:
        return True
    return status_of(exc) in RETRYABLE_STATUSES


def retry_delay(exc: Exception, attempt: int) -> float:
    """Janela informada pelo provedor, quando ela existe."""
    match = _RETRY_HINT.search(str(exc))
    if match:
        return float(match.group(1)) + 0.5
    return 1.5 * (attempt + 1)


def friendly_message(exc: Exception, capability: str = "de IA") -> str:
    if status_of(exc) == 429:
        return (
            "A cota da chave Gemini estourou. O plano gratuito permite cerca de 20 "
            "requisições por minuto. Espere um instante e tente de novo."
        )
    if type(exc).__name__ in TRANSIENT_NAMES:
        return f"O serviço {capability} não respondeu a tempo. Tente de novo."
    if status_of(exc) in RETRYABLE_STATUSES:
        return f"O serviço {capability} está instável agora. Tente de novo em instantes."
    return f"O serviço {capability} recusou a requisição."

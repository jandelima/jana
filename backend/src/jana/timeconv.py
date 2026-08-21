"""Convenções temporais da Jana, conforme a seção 6.4 da especificação técnica.

Distinção que organiza este módulo, e que é a origem do bug corrigido no corte
de 17 de agosto de 2026:

- **instante**: um ponto na linha do tempo. ``created_at``, ``updated_at``,
  ``expires_at``. Pertence a UTC e nada mais.
- **hora civil**: o que o usuário quis dizer ao falar "quinta às 14h". Só existe
  em relação a um fuso nomeado. ``starts_at``, ``due_at``, ``scheduled_for``.

Guardar hora civil como instante sem registrar o fuso é uma perda de informação
que só aparece quando as regras do fuso mudam ou quando o dado sai da máquina.
Por isso eventos carregam o fuso civil junto, em vez de apenas o instante.
"""

from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

DEFAULT_TIMEZONE_NAME = "America/Sao_Paulo"
DEFAULT_TIMEZONE = ZoneInfo(DEFAULT_TIMEZONE_NAME)

# Colunas que representam hora civil — o que o usuário quis dizer — e não um
# instante de auditoria. Antes da normalização elas eram gravadas no fuso local,
# enquanto os demais carimbos eram gravados em UTC. É essa assimetria que a
# migração 0003 desfaz, e que o desfazimento de ações antigas precisa conhecer.
CIVIL_TIME_FIELDS = frozenset({"starts_at", "ends_at", "due_at", "scheduled_for"})

_EMPTY = {"", "none", "null", "n/a", "nao se aplica", "não se aplica", "-"}
_FALLBACK_FORMATS = ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d")


def zone(name: str | None) -> ZoneInfo:
    """Resolve um identificador IANA, caindo no padrão quando for inválido."""
    if not name:
        return DEFAULT_TIMEZONE
    try:
        return ZoneInfo(name)
    except Exception:  # noqa: BLE001 - identificador desconhecido vira o padrão
        return DEFAULT_TIMEZONE


def to_default_timezone(value: datetime) -> datetime:
    """Interpreta uma hora civil ingênua no fuso padrão da Jana."""
    return value if value.tzinfo else value.replace(tzinfo=DEFAULT_TIMEZONE)


def ensure_utc(value: datetime) -> datetime:
    """Trata um valor ingênuo como UTC. Use apenas para instantes, nunca para hora civil."""
    return (value if value.tzinfo else value.replace(tzinfo=UTC)).astimezone(UTC)


def civil(value: datetime, timezone_name: str | None = None) -> datetime:
    """Converte um instante para a hora de parede do fuso indicado."""
    return value.astimezone(zone(timezone_name))


def parse_datetime(value: Any) -> datetime | None:
    """Aceita o que o modelo realmente devolve, não só ISO 8601 perfeito.

    Datas sem fuso são interpretadas como hora civil no fuso padrão. Valores
    irrecuperáveis viram ``None``, para que a ação seja proposta com pendência
    em vez de derrubar o plano inteiro.
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        return to_default_timezone(value)

    raw = str(value).strip()
    if raw.casefold() in _EMPTY:
        return None
    raw = raw.removesuffix("Z") + "+00:00" if raw.endswith("Z") else raw
    try:
        return to_default_timezone(datetime.fromisoformat(raw))
    except ValueError:
        pass
    for fmt in _FALLBACK_FORMATS:
        try:
            return to_default_timezone(datetime.strptime(raw, fmt))
        except ValueError:
            continue
    return None

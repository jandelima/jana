"""Recorrência de agenda segundo o RFC 5545 (iCalendar).

Antes deste módulo, ``calendar_events.recurrence`` era um campo *write-only*: a
Jana gravava "toda segunda" como texto, afirmava na resposta que o compromisso
passara a se repetir, e nada expandia a regra. Nenhuma ocorrência futura existia.
Era a mesma desonestidade já corrigida para ``starts_at``, mas sobre uma
capacidade inexistente em vez de um dado faltante.

Decisões de projeto, e por quê:

- **A regra é um RRULE do RFC 5545.** É o padrão que calendários reais falam, o
  que mantém a agenda exportável e evita inventar uma gramática privada. A
  expansão usa ``dateutil.rrule``, que implementa a especificação e é testado há
  duas décadas.

- **Ocorrências não são materializadas.** Uma regra sem fim gera infinitas datas;
  gravá-las exigiria escolher um horizonte arbitrário e recalcular para sempre.
  A prática dos calendários — e do CalDAV — é guardar o mestre com a regra e
  expandir sob demanda para a janela consultada. Só o que *desvia* da regra vira
  linha no banco.

- **Exceções são sobrescritas explícitas.** "Cancele somente o evento desta
  semana" vira um ``CalendarEventOverride`` com o ``RECURRENCE-ID`` daquela
  ocorrência — equivalente ao ``EXDATE``/``RECURRENCE-ID`` do RFC. Isso preserva
  a regra intacta e mantém o histórico do que foi alterado.

- **A expansão acontece na hora civil do evento**, não em UTC. "Toda quinta às
  14h" significa 14h no relógio de parede; expandir em UTC faria o horário
  escorregar uma hora na virada do horário de verão. Por isso o evento guarda o
  fuso IANA junto do instante.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from dateutil import rrule as du

from jana.timeconv import zone

FREQUENCIES = {
    "DAILY": du.DAILY,
    "WEEKLY": du.WEEKLY,
    "MONTHLY": du.MONTHLY,
    "YEARLY": du.YEARLY,
}

WEEKDAYS = {
    "MO": du.MO, "TU": du.TU, "WE": du.WE, "TH": du.TH,
    "FR": du.FR, "SA": du.SA, "SU": du.SU,
}

# Limite de segurança: uma regra diária sem fim consultada numa janela larga não
# pode gerar uma lista sem teto.
MAX_OCCURRENCES = 500

_DAY_NAMES = {
    "MO": "segunda", "TU": "terça", "WE": "quarta", "TH": "quinta",
    "FR": "sexta", "SA": "sábado", "SU": "domingo",
}

_FREQ_NAMES = {
    "DAILY": ("todo dia", "dias"),
    "WEEKLY": ("toda semana", "semanas"),
    "MONTHLY": ("todo mês", "meses"),
    "YEARLY": ("todo ano", "anos"),
}

# Frases brasileiras comuns -> (frequência, dias da semana). Usado apenas como
# rede de segurança quando o modelo manda texto sem a regra estruturada; o
# caminho normal é o modelo emitir a estrutura e o backend validá-la.
_PHRASES: list[tuple[tuple[str, ...], str, tuple[str, ...]]] = [
    (("todo dia", "todos os dias", "diariamente"), "DAILY", ()),
    (("toda segunda", "todas as segundas", "segundas-feiras"), "WEEKLY", ("MO",)),
    (("toda terca", "todas as tercas", "tercas-feiras"), "WEEKLY", ("TU",)),
    (("toda quarta", "todas as quartas", "quartas-feiras"), "WEEKLY", ("WE",)),
    (("toda quinta", "todas as quintas", "quintas-feiras"), "WEEKLY", ("TH",)),
    (("toda sexta", "todas as sextas", "sextas-feiras"), "WEEKLY", ("FR",)),
    (("todo sabado", "todos os sabados"), "WEEKLY", ("SA",)),
    (("todo domingo", "todos os domingos"), "WEEKLY", ("SU",)),
    (("toda semana", "semanalmente", "semanal"), "WEEKLY", ()),
    (("todo mes", "mensalmente", "mensal"), "MONTHLY", ()),
    (("todo ano", "anualmente", "anual"), "YEARLY", ()),
]


class InvalidRecurrence(ValueError):
    """A regra proposta não pôde ser convertida num RRULE válido."""


@dataclass(frozen=True, slots=True)
class Occurrence:
    """Uma ocorrência concreta, já resolvida contra as sobrescritas."""

    series_id: str
    occurrence_start: datetime
    starts_at: datetime
    ends_at: datetime | None
    title: str
    description: str | None
    status: str
    overridden: bool


def build_rrule(
    freq: str | None,
    *,
    interval: int | None = None,
    byday: str | None = None,
    count: int | None = None,
    until: datetime | None = None,
) -> str | None:
    """Monta e valida um RRULE a partir dos campos estruturados propostos pela IA.

    Devolve ``None`` quando não há recorrência. Levanta ``InvalidRecurrence``
    quando há intenção de recorrência mas os dados não formam uma regra válida —
    a diferença importa, porque só o segundo caso deve virar pendência.
    """
    if not freq:
        return None
    freq = freq.strip().upper()
    if freq not in FREQUENCIES:
        raise InvalidRecurrence(f"Frequência desconhecida: {freq!r}.")

    parts = [f"FREQ={freq}"]

    if interval and interval > 1:
        if interval > 366:
            raise InvalidRecurrence("Intervalo de recorrência fora do razoável.")
        parts.append(f"INTERVAL={int(interval)}")

    if byday:
        days = [item.strip().upper() for item in byday.replace(" ", ",").split(",") if item.strip()]
        unknown = [day for day in days if day not in WEEKDAYS]
        if unknown:
            raise InvalidRecurrence(f"Dia da semana desconhecido: {', '.join(unknown)}.")
        if days:
            parts.append(f"BYDAY={','.join(days)}")

    if count and until:
        raise InvalidRecurrence("Use COUNT ou UNTIL, nunca os dois.")
    if count:
        if count < 1 or count > MAX_OCCURRENCES:
            raise InvalidRecurrence("Quantidade de repetições fora do razoável.")
        parts.append(f"COUNT={int(count)}")
    if until:
        parts.append(f"UNTIL={until.astimezone(UTC).strftime('%Y%m%dT%H%M%SZ')}")

    rule = ";".join(parts)
    validate(rule)
    return rule


def validate(rule: str) -> None:
    """Confirma que o RRULE é interpretável antes de gravá-lo."""
    try:
        du.rrulestr(f"RRULE:{rule}", dtstart=datetime(2026, 1, 1, tzinfo=UTC))
    except Exception as exc:  # noqa: BLE001 - qualquer falha do parser é inválida
        raise InvalidRecurrence(f"Regra de recorrência inválida: {exc}") from exc


def parse_phrase(text: str | None) -> str | None:
    """Converte frases brasileiras comuns num RRULE. Rede de segurança, não o caminho principal.

    Devolve ``None`` quando não reconhece a frase — e é justamente esse ``None``
    que impede a Jana de afirmar que gravou uma recorrência que não existe.
    """
    if not text:
        return None
    normalized = _fold(text)
    for phrases, freq, days in _PHRASES:
        if any(phrase in normalized for phrase in phrases):
            return build_rrule(freq, byday=",".join(days) if days else None)
    return None


def _fold(text: str) -> str:
    import unicodedata

    stripped = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return " ".join(stripped.casefold().split())


def describe(rule: str | None) -> str | None:
    """Descrição em português, derivada da regra gravada — nunca do texto do modelo.

    Gerar a descrição a partir da regra é o que garante que a interface e a fala
    da Jana digam exatamente aquilo que o backend é capaz de cumprir.
    """
    if not rule:
        return None
    parts = dict(
        piece.split("=", 1) for piece in rule.split(";") if "=" in piece
    )
    freq = parts.get("FREQ", "")
    interval = int(parts.get("INTERVAL", 1))
    names = _FREQ_NAMES.get(freq)
    if not names:
        return rule

    if interval > 1:
        base = f"a cada {interval} {names[1]}"
    else:
        base = names[0]

    if days := parts.get("BYDAY"):
        labels = [_DAY_NAMES.get(day, day) for day in days.split(",")]
        joined = labels[0] if len(labels) == 1 else f"{', '.join(labels[:-1])} e {labels[-1]}"
        base = f"a cada {interval} semanas ({joined})" if interval > 1 else f"toda {joined}"

    if count := parts.get("COUNT"):
        base += f", {count} vezes"
    if until := parts.get("UNTIL"):
        try:
            end = datetime.strptime(until, "%Y%m%dT%H%M%SZ")
            base += f", até {end.strftime('%d/%m/%Y')}"
        except ValueError:
            pass
    return base


def expand(
    *,
    series_id: str,
    rule: str | None,
    starts_at: datetime,
    ends_at: datetime | None,
    timezone_name: str | None,
    title: str,
    description: str | None,
    status: str,
    overrides: dict[datetime, "OverrideLike"] | None,
    window_start: datetime,
    window_end: datetime,
) -> list[Occurrence]:
    """Ocorrências dentro da janela, com as sobrescritas já aplicadas.

    Sem regra, o evento é a sua própria ocorrência única — assim quem consome não
    precisa saber se o evento é ou não recorrente.
    """
    overrides = overrides or {}
    duration = (ends_at - starts_at) if ends_at else None

    if not rule:
        if window_start <= starts_at <= window_end:
            return _resolve(
                series_id, starts_at, starts_at, duration, title, description, status, overrides
            )
        return []

    # A expansão acontece no relógio de parede do evento; o horário informado
    # pelo usuário é que deve permanecer estável, não o deslocamento em UTC.
    local_zone = zone(timezone_name)
    local_start = starts_at.astimezone(local_zone)
    rule_set = du.rrulestr(f"RRULE:{rule}", dtstart=local_start)

    occurrences: list[Occurrence] = []
    for local in rule_set.between(
        window_start.astimezone(local_zone),
        window_end.astimezone(local_zone),
        inc=True,
    ):
        moment = local.astimezone(UTC)
        occurrences.extend(
            _resolve(
                series_id, moment, moment, duration, title, description, status, overrides
            )
        )
        if len(occurrences) >= MAX_OCCURRENCES:
            break
    return occurrences


class OverrideLike:
    """Protocolo estrutural das sobrescritas — evita importar os modelos aqui."""

    occurrence_start: datetime
    status: str | None
    starts_at: datetime | None
    ends_at: datetime | None
    title: str | None
    description: str | None


def _resolve(
    series_id: str,
    occurrence_start: datetime,
    default_start: datetime,
    duration: timedelta | None,
    title: str,
    description: str | None,
    status: str,
    overrides: dict[datetime, OverrideLike],
) -> list[Occurrence]:
    override = overrides.get(occurrence_start)
    starts_at = (override.starts_at if override and override.starts_at else default_start)
    ends_at = (
        override.ends_at
        if override and override.ends_at
        else (starts_at + duration if duration else None)
    )
    return [
        Occurrence(
            series_id=series_id,
            occurrence_start=occurrence_start,
            starts_at=starts_at,
            ends_at=ends_at,
            title=(override.title if override and override.title else title),
            description=(
                override.description if override and override.description else description
            ),
            status=(override.status if override and override.status else status),
            overridden=override is not None,
        )
    ]

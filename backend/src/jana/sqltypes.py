"""Tipos de coluna que impõem invariantes no nível da persistência.

O bug que motivou este módulo: ``DateTime(timezone=True)`` **não guarda fuso no
SQLite**. O driver descarta o deslocamento e grava a hora de parede. Como
``utc_now()`` produzia UTC e ``_coerce_datetime`` produzia America/Sao_Paulo,
duas colunas da mesma tabela passaram a guardar bases diferentes sem nenhum
sinal — ``interactions.created_at`` em UTC e ``calendar_events.starts_at`` em
horário local. A interface exibia as interações três horas adiantadas.

A correção não é converter nos pontos de uso, porque isso depende de todo código
futuro lembrar de fazê-lo. A invariante passa a ser imposta pelo tipo: só entra
datetime consciente de fuso, e o que entra é normalizado para UTC. Um datetime
ingênuo agora é um erro alto e imediato, não uma corrupção silenciosa.
"""

from datetime import UTC, datetime

from sqlalchemy import DateTime
from sqlalchemy.types import TypeDecorator


class UTCDateTime(TypeDecorator):
    """Instante absoluto, sempre gravado em UTC e sempre devolvido consciente.

    O SQLite não tem tipo com fuso: para ele guardamos UTC ingênuo, que é
    inequívoco porque a base é conhecida. Bancos com suporte nativo, como o
    PostgreSQL, recebem o valor consciente e cuidam do resto.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError(
                "Datetime sem fuso chegou à persistência. Toda data deve ser "
                "consciente de fuso; use jana.timeconv.to_default_timezone quando "
                "a origem for uma hora civil informada pelo usuário."
            )
        value = value.astimezone(UTC)
        return value.replace(tzinfo=None) if dialect.name == "sqlite" else value

    def process_result_value(self, value: datetime | None, dialect) -> datetime | None:
        del dialect
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)

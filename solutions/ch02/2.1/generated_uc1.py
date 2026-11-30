"""Згенеровано ToPythonIds (завдання 2.1-4) з проєктної моделі UC1: навігованість і «id»."""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum


class СтатусЗамовлення(Enum):
    СТВОРЕНО = "створено"
    ОПЛАЧЕНО = "оплачено"
    СКАСОВАНО = "скасовано"


@dataclass(frozen=True)
class Гроші:
    копійки: int  # атрибут
    валюта: str  # атрибут


@dataclass
class Клієнт:
    ід: str  # «id»
    імʼя: str  # атрибут


@dataclass
class Продавець:
    ід: str  # «id»
    назва: str  # атрибут
    мінімальна_сума: Гроші  # атрибут


@dataclass
class Товар:
    ід: str  # «id»
    назва: str  # атрибут
    ціна: Гроші  # атрибут
    продавець_ід: str  # → Продавець за «id» (асоціація «пропонує»)


@dataclass(frozen=True)
class ПозиціяЗамовлення:
    кількість: int  # атрибут
    ціна: Гроші  # атрибут
    товар_ід: str  # → Товар за «id» (посилання-атрибут)


@dataclass
class Замовлення:
    номер: str  # «id»
    клієнт_ід: str  # → Клієнт за «id» (асоціація «оформлює»)
    продавець_ід: str  # → Продавець за «id» (асоціація «розміщене в»)
    статус: СтатусЗамовлення | None = None  # атрибут
    позиції: list[ПозиціяЗамовлення] = field(default_factory=list)  # композиція «містить»

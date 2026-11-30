"""Підрозділ 1.3. Фрагмент кейсу мовою Python 3.12+ (dataclass, Protocol, Enum, match)."""
import sys
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Protocol


@dataclass(frozen=True)
class Гроші:                                   # тип даних: незмінний, рівність за значенням
    копійки: int
    валюта: str = "UAH"

    def плюс(self, інші: "Гроші") -> "Гроші":
        if інші.валюта != self.валюта:
            raise ValueError("різні валюти")
        return Гроші(self.копійки + інші.копійки, self.валюта)

    def мінус(self, інші: "Гроші") -> "Гроші":
        return self.плюс(Гроші(-інші.копійки, інші.валюта))

    def помножити(self, n: int) -> "Гроші":
        return Гроші(self.копійки * n, self.валюта)

    def частка(self, відсотки: int) -> "Гроші":
        return Гроші(self.копійки * відсотки // 100, self.валюта)

    def __str__(self) -> str:
        return f"{self.копійки // 100}.{self.копійки % 100:02d} {self.валюта}"


НУЛЬ = Гроші(0)


class СтатусЗамовлення(Enum):
    ЧЕРНЕТКА = auto()
    ОФОРМЛЕНО = auto()
    ОПЛАЧЕНО = auto()


class ПравилоЗнижки(Protocol):               # відкрита ієрархія: структурна підтипізація
    def знижка(self, сума: Гроші) -> Гроші: ...


@dataclass(frozen=True)
class ЗнижкаВідСуми:
    поріг: Гроші
    відсотки: int

    def знижка(self, сума: Гроші) -> Гроші:
        return сума.частка(self.відсотки) if сума.копійки >= self.поріг.копійки else НУЛЬ


class БезЗнижки:
    def знижка(self, сума: Гроші) -> Гроші:
        return НУЛЬ


# закрита ієрархія: тип-сума з трьох варіантів
@dataclass(frozen=True)
class Картка:
    маска: str


@dataclass(frozen=True)
class Готівка:
    pass


@dataclass(frozen=True)
class Бонуси:
    кількість: int


type Оплата = Картка | Готівка | Бонуси


def опис(оплата: Оплата) -> str:
    match оплата:
        case Картка(маска):
            return f"картка {маска}"
        case Готівка():
            return "готівка курʼєру"
        case Бонуси(кількість):
            return f"{кількість} бонусів"


def можна_повернути(оплата: Оплата) -> bool:
    return not isinstance(оплата, Готівка)


@dataclass(frozen=True)
class Позиція:
    назва: str
    ціна: Гроші
    кількість: int


class Замовлення:
    def __init__(self, номер: str):
        self._номер = номер
        self._позиції: list[Позиція] = []
        self._статус = СтатусЗамовлення.ЧЕРНЕТКА

    def додати(self, п: Позиція) -> None:
        if self._статус is not СтатусЗамовлення.ЧЕРНЕТКА:
            raise RuntimeError("замовлення вже оформлено")
        self._позиції.append(п)

    def оформити(self) -> None:
        if not self._позиції:
            raise RuntimeError("порожнє замовлення")
        self._статус = СтатусЗамовлення.ОФОРМЛЕНО

    def сума(self) -> Гроші:
        с = НУЛЬ
        for п in self._позиції:
            с = с.плюс(п.ціна.помножити(п.кількість))
        return с

    def до_сплати(self, правило: ПравилоЗнижки) -> Гроші:
        с = self.сума()
        return с.мінус(правило.знижка(с))


def так_ні(b: bool) -> str:
    return "так" if b else "ні"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    з = Замовлення("1024")
    з.додати(Позиція("Борщ", Гроші(15000), 2))
    з.додати(Позиція("Пампушки", Гроші(8500), 1))
    з.оформити()
    print(f"Сума: {з.сума()}")
    print(f"До сплати (знижка від суми): {з.до_сплати(ЗнижкаВідСуми(Гроші(30000), 10))}")
    print(f"До сплати (без знижки): {з.до_сплати(БезЗнижки())}")
    try:
        з.додати(Позиція("Узвар", Гроші(4000), 1))
        print("Зміна після оформлення: дозволено")
    except RuntimeError:
        print("Зміна після оформлення: відхилено")
    for о in (Картка("**** 4242"), Готівка(), Бонуси(500)):
        print(f"{опис(о)} | повернення: {так_ні(можна_повернути(о))}")
    print(f"Гроші рівні за значенням: {так_ні(Гроші(100) == Гроші(100))}")

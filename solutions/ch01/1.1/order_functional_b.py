"""Зміна Б (вага замовлення) у функційній версії. Функційна версія: незмінні дані, чисті функції, правила — функції вищого порядку."""
from decimal import Decimal
from functools import reduce
from typing import Callable, NamedTuple


class Позиція(NamedTuple):
    назва: str
    ціна: Decimal
    кількість: int
    вага_г: int = 0                                 # зміна Б: нове поле


class Замовлення(NamedTuple):
    позиції: tuple
    самовивіз: bool = False


Правило = Callable[[Decimal], Decimal]            # правило знижки — просто функція


def сума(з: Замовлення) -> Decimal:
    return reduce(lambda акум, п: акум + п.ціна * п.кількість, з.позиції, Decimal("0"))


def знижка_від_суми(поріг: Decimal, частка: Decimal) -> Правило:
    return lambda с: (с * частка).quantize(Decimal("0.01")) if с >= поріг else Decimal("0")


def доставка(вартість: Decimal, поріг: Decimal) -> Callable[[Замовлення, Decimal], Decimal]:
    return lambda з, с: Decimal("0") if з.самовивіз or с >= поріг else вартість


def до_сплати(з: Замовлення, правило: Правило, тариф) -> Decimal:
    с = сума(з)
    після_знижки = с - правило(с)
    return після_знижки + тариф(з, після_знижки)


def вага(з: Замовлення) -> int:                     # зміна Б: нова функція
    return sum(п.вага_г * п.кількість for п in з.позиції)

from enum import Enum
from abc import ABC, abstractmethod
from typing import Optional, List, Any, Type


class Гроші:
    def __init__(self, копійки: int, валюта: str = "UAH"):
        if копійки < 0:
            raise ValueError("Кількість копійок не може бути від'ємною")
        self.копійки = копійки
        self.валюта = валюта

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, Гроші):
            return False
        return self.копійки == other.копійки and self.валюта == other.валюта

    def __add__(self, other: "Гроші") -> "Гроші":
        if not isinstance(other, Гроші):
            raise TypeError("Операція '+' не підтримується між Гроші та іншими типами")
        if self.валюта != other.валюта:
            raise ValueError("Неможливо додавати Гроші різних валют")
        return Гроші(self.копійки + other.копійки, self.валюта)

    def __sub__(self, other: "Гроші") -> "Гроші":
        if not isinstance(other, Гроші):
            raise TypeError("Операція '-' не підтримується між Гроші та іншими типами")
        if self.валюта != other.валюта:
            raise ValueError("Неможливо віднімати Гроші різних валют")
        if self.копійки < other.копійки:
            raise ValueError("Неможливо відняти більшу суму від меншої")
        return Гроші(self.копійки - other.копійки, self.валюта)

    def __mul__(self, n: int) -> "Гроші":
        if n < 0:
            raise ValueError("Множення на від'ємне число не підтримується")
        return Гроші(self.копійки * n, self.валюта)

    def __truediv__(self, n: int) -> "Гроші":
        if n <= 0:
            raise ValueError("Ділення на нуль або від'ємне число не підтримується")
        return Гроші(self.копійки // n, self.валюта)

    def __str__(self) -> str:
        гривні = self.копійки // 100
        копійки = self.копійки % 100
        return f"{гривні}.{копійки:02d} {self.валюта}"

    def частка(self, відсотки: int) -> "Гроші":
        if відсотки < 0:
            raise ValueError("Відсотки не можуть бути від'ємними")
        return Гроші(self.копійки * відсотки // 100, self.валюта)

    def __repr__(self) -> str:
        return f"Гроші(копійки={self.копійки}, валюта='{self.валюта}')"


class СтатусЗамовлення(Enum):
    ЧЕРНЕТКА = 1
    ОФОРМЛЕНО = 2
    ОПЛАЧЕНО = 3


class Позиція:
    def __init__(self, назва: str, ціна: Гроші, кількість: int):
        self.назва = назва
        self.ціна = ціна
        self.кількість = кількість

    def сума(self) -> Гроші:
        return self.ціна * self.кількість

    def __str__(self) -> str:
        return f"{self.назва} {self.ціна} × {self.кількість}"

    def __repr__(self) -> str:
        return f"Позиція(назва='{self.назва}', ціна={self.ціна}, кількість={self.кількість})"


class ПравилоЗнижки(ABC):
    @abstractmethod
    def знижка(self, сума: Гроші) -> Гроші:
        pass


class ЗнижкаВідСуми(ПравилоЗнижки):
    def __init__(self, поріг: Гроші, відсотки: int):
        self.поріг = поріг
        self.відсотки = відсотки

    def знижка(self, сума: Гроші) -> Гроші:
        if сума >= self.поріг:
            return сума.частка(self.відсотки)
        return Гроші(0, сума.валюта)

    def __str__(self):
        return f"Знижка від суми: {self.поріг}, {self.відсотки}%"


class БезЗнижки(ПравилоЗнижки):
    def знижка(self, сума: Гроші) -> Гроші:
        return Гроші(0, сума.валюта)

    def __str__(self):
        return "Без знижки"


class Оплата(ABC):
    @abstractmethod
    def опис(self) -> str:
        pass

    @abstractmethod
    def можна_повернути(self) -> bool:
        pass


class Картка(Оплата):
    def __init__(self, маска: str):
        self.маска = маска

    def опис(self) -> str:
        return f"Картка: {self.маска}"

    def можна_повернути(self) -> bool:
        return True

    def __str__(self):
        return self.опис()


class Готівка(Оплата):
    def опис(self) -> str:
        return "Готівка"

    def можна_повернути(self) -> bool:
        return False

    def __str__(self):
        return self.опис()


class Бонуси(Оплата):
    def __init__(self, кількість: int):
        self.кількість = кількість

    def опис(self) -> str:
        return f"Бонуси: {self.кількість} балів"

    def можна_повернути(self) -> bool:
        return False

    def __str__(self):
        return self.опис()


def опис(оплата: Оплата) -> str:
    if isinstance(оплата, Картка):
        return f"Картка: {оплата.маска}"
    elif isinstance(оплата, Готівка):
        return "Готівка"
    elif isinstance(оплата, Бонуси):
        return f"Бонуси: {оплата.кількість} балів"
    else:
        raise ValueError("Невідомий тип оплати")


def можна_повернути(оплата: Оплата) -> bool:
    if isinstance(оплата, Картка):
        return True
    elif isinstance(оплата, Готівка):
        return False
    elif isinstance(оплата, Бонуси):
        return False
    else:
        raise ValueError("Невідомий тип оплати")


class Замовлення:
    def __init__(self, номер: str):
        self.номер = номер
        self.статус = СтатусЗамовлення.ЧЕРНЕТКА
        self.позиції: List[Позиція] = []

    def додати(self, п: Позиція) -> None:
        if self.статус != СтатусЗамовлення.ЧЕРНЕТКА:
            raise Exception("Неможливо додати позицію після оформлення замовлення")
        self.позиції.append(п)

    def оформлення(self) -> None:
        self.статус = СтатусЗамовлення.ОФОРМЛЕНО

    def сума(self) -> Гроші:
        return sum(позиція.сума() for позиція in self.позиції)

    def до_сплати(self, пр: ПравилоЗнижки) -> Гроші:
        сума = self.сума()
        знижка = пр.знижка(сума)
        return сума - знижка

    def __str__(self) -> str:
        return f"Замовлення №{self.номер}, статус: {self.статус.name}, суми: {self.сума()}"


def main():
    # Створення замовлення
    замовлення = Замовлення("1024")
    борщ = Позиція("Борщ", Гроші(15000), 2)
    пампушки = Позиція("Пампушки", Гроші(8500), 1)
    замовлення.додати(борщ)
    замовлення.додати(пампушки)
    замовлення.оформлення()

    # Виведення суми
    print(f"Сума замовлення: {замовлення.сума()}")

    # Створення правил знижки
    знижка_10_від_300 = ЗнижкаВідСуми(Гроші(30000), 10)
    без_знижки = БезЗнижки()

    # Виведення до сплати
    print(f"До сплати зі знижкою: {замовлення.до_сплати(знижка_10_від_300)}")
    print(f"До сплати без знижки: {замовлення.до_сплати(без_знижки)}")

    # Спроба додати позицію після оформлення
    try:
        замовлення.додати(Позиція("Десерт", Гроші(10000), 1))
    except Exception as e:
        print(f"Помилка додавання позиції: {e}")

    # Опис і можливість повернення для різних способів оплати
    картка = Картка("**** 4242")
    готівка = Готівка()
    бонуси = Бонуси(500)

    print(f"Опис картки: {опис(картка)}")
    print(f"Можна повернути картку: {можна_повернути(картка)}")
    print(f"Опис готівки: {опис(готівка)}")
    print(f"Можна повернути готівку: {можна_повернути(готівка)}")
    print(f"Опис бонусів: {опис(бонуси)}")
    print(f"Можна повернути бонуси: {можна_повернути(бонуси)}")

    # Перевірка рівності Гроші
    print(f"Гроші(100) == Гроші(100): {Гроші(100) == Гроші(100)}")


if __name__ == "__main__":
    main()

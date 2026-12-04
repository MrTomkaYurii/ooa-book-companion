from enum import Enum
from abc import ABC, abstractmethod
from typing import Optional, List, Union, TypeVar, Generic

T = TypeVar('T')

class Гроші:
    def __init__(self, копійки: int, валюта: str = "UAH"):
        self.валюта = валюта
        self.копійки = копійки

    def __eq__(self, other: 'Гроші') -> bool:
        if not isinstance(other, Гроші):
            return False
        return self.валюта == other.валюта and self.копійки == other.копійки

    def __add__(self, other: 'Гроші') -> 'Гроші':
        if self.валюта != other.валюта:
            raise ValueError("Cannot add different currencies")
        return Гроші(self.копійки + other.копійки, self.валюта)

    def __sub__(self, other: 'Гроші') -> 'Гроші':
        if self.валюта != other.валюта:
            raise ValueError("Cannot subtract different currencies")
        return Гроші(self.копійки - other.копійки, self.валюта)

    def __mul__(self, n: int) -> 'Гроші':
        return Гроші(self.копійки * n, self.валюта)

    def __truediv__(self, n: int) -> 'Гроші':
        if n == 0:
            raise ZeroDivisionError("Division by zero is not allowed")
        return Гроші(self.копійки // n, self.валюта)

    def __str__(self):
        return f"{self.валюта} {self.копійки / 100:.2f}"

    def частка(self, відсотки: int) -> 'Гроші':
        return Гроші(self.копійки * відсотки // 100, self.валюта)

class Позиція:
    def __init__(self, назва: str, ціна: Гроші, кількість: int):
        self.назва = назва
        self.ціна = ціна
        self.кількість = кількість

    def сума(self) -> Гроші:
        return self.ціна * self.кількість

class СтатусЗамовлення(Enum):
    ЧЕРНЕТКА = 1
    ОФОРМЛЕНО = 2
    ОПЛАЧЕНО = 3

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

class БезЗнижки(ПравилоЗнижки):
    def знижка(self, сума: Гроші) -> Гроші:
        return Гроші(0, сума.валюта)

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

class Готівка(Оплата):
    def опис(self) -> str:
        return "Готівка"

    def можна_повернути(self) -> bool:
        return False

class Бонуси(Оплата):
    def __init__(self, кількість: int):
        self.кількість = кількість

    def опис(self) -> str:
        return f"Бонуси: {self.кількість} балів"

    def можна_повернути(self) -> bool:
        return True

class Замовлення:
    def __init__(self, номер: str):
        self.номер = номер
        self.позиції: List[Позиція] = []
        self.статус = СтатусЗамовлення.ЧЕРНЕТКА

    def додати(self, п: Позиція):
        if self.статус != СтатусЗамовлення.ЧЕРНЕТКА:
            raise Exception("Неможливо додати позицію після оформлення замовлення")
        self.позиції.append(п)

    def оформити(self):
        self.статус = СтатусЗамовлення.ОФОРМЛЕНО

    def сума(self) -> Гроші:
        return sum(п.сума() for п in self.позиції)

    def до_сплати(self, пр: ПравилоЗнижки) -> Гроші:
        return self.сума() - пр.знижка(self.сума())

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
        return True
    else:
        raise ValueError("Невідомий тип оплати")

def main():
    # Створення замовлення
    замовлення = Замовлення("1024")
    борщ = Позиція("Борщ", Гроші(15000), 2)  # 150.00×2
    пампушки = Позиція("Пампушки", Гроші(8500), 1)  # 85.00×1
    замовлення.додати(борщ)
    замовлення.додати(пампушки)
    замовлення.оформити()

    # Виведення суми
    print(f"Сума замовлення: {замовлення.сума()}")

    # Знижка 10% від 300.00
    пр_знижка = ЗнижкаВідСуми(Гроші(30000), 10)
    print(f"Сума до сплати зі знижкою: {замовлення.до_сплати(пр_знижка)}")

    # Без знижки
    пр_без_знижки = БезЗнижки()
    print(f"Сума до сплати без знижки: {замовлення.до_сплати(пр_без_знижки)}")

    # Спроба додати позицію після оформлення
    try:
        замовлення.додати(Позиція("Салат", Гроші(12000), 1))
    except Exception as e:
        print(f"Помилка: {e}")

    # Опис картки
    картка = Картка("**** 4242")
    print(опис(картка))
    print(f"Можна повернути картку? {можна_повернути(картка)}")

    # Готівка
    готівка = Готівка()
    print(опис(готівка))
    print(f"Можна повернути готівку? {можна_повернути(готівка)}")

    # Бонуси
    бонуси = Бонуси(500)
    print(опис(бонуси))
    print(f"Можна повернути бонуси? {можна_повернути(бонуси)}")

    # Перевірка рівності Гроші
    print(f"Гроші(100) == Гроші(100)? {Гроші(100) == Гроші(100)}")

if __name__ == "__main__":
    main()

# Синтетичний зразок для калібрування checklist_13.py (НЕ відповідь LLM): типові помилки М1, М3, М5, М6, М9.
class Гроші:
    def __init__(self, копійки, валюта="UAH"):
        self.копійки = копійки
        self.валюта = валюта


class Оплата: ...
class Картка(Оплата): ...
class Готівка(Оплата): ...


class Замовлення:
    def __init__(self, номер):
        self.номер = номер
        self.позиції = []

    def опис(self, оплата):
        match оплата:
            case Картка():
                return "картка"
            case _:
                return "інше"

    def зберегти(self):
        try:
            open("x")
        except OSError:
            pass

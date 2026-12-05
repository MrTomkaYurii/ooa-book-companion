# A synthetic sample for calibrating checklist_13.py (NOT an LLM answer): typical mistakes M1, M3, M5, M6, M9.
class Money:
    def __init__(self, minor, currency="UAH"):
        self.minor = minor
        self.currency = currency


class Payment: ...
class Card(Payment): ...
class Cash(Payment): ...


class Order:
    def __init__(self, number):
        self.number = number
        self.items = []

    def describe(self, payment):
        match payment:
            case Card():
                return "card"
            case _:
                return "other"

    def save(self):
        try:
            open("x")
        except OSError:
            pass

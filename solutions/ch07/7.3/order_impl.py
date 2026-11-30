"""Завдання 7.3-4. Реалізація класу «Замовлення» з твердженнями з контрактів v6 та інваріантів Ж1–Ж9.

Реалізовано лише операції прийнятиЗамовлення, прийнятиПризначення, скасуватиОператором. Відмова за
передумовою — звичайна поведінка (виняток Відмова), а порушення постумови, рамки чи інваріанта — вада
реалізації (виняток Порушення). Прапорець assertions вимикає перевірку тверджень, не передумов.
"""
import copy
import functools

ACTIVE = ("готується", "готово", "переданоКурʼєру", "доставлено")


class Refusal(Exception):
    pass


class Violation(Exception):
    pass


class Courier:
    def __init__(self, name):
        self.name, self.deliveries = name, []


class Delivery:
    def __init__(self, address, planned, actual=None):
        self.address, self.planned, self.actual, self.courier = address, planned, actual, None

    def assign(self, courier):
        self.release()
        self.courier = courier
        courier.deliveries.append(self)

    def release(self):
        if self.courier:
            self.courier.deliveries.remove(self)
            self.courier = None


class Payment:
    def __init__(self, kind, amount, currency, time):
        self.kind, self.amount, self.currency, self.time = kind, amount, currency, time


class Order:
    total, currency, seller_address, created = 225, "UAH", "Хрещатик, 10", 720     # час — у хвилинах доби

    def __init__(self, method, status="створено", assertions=True, defect=None, extra=False):
        self.extra = extra
        self.method, self.status = method, status
        self.assertions, self.defect = assertions, defect
        self.delivery = Delivery("Січових Стрільців, 21", self.created + 45)
        self.payments = []
        self.now = self.created + 15

    # ---------------------------------------------------------------- твердження
    def state(self):
        """Усе спостережуване — для перевірки рамки."""
        return {"статус": self.status, "спосіб": self.method, "адреса": self.delivery.address,
                "плановийЧас": self.delivery.planned, "фактичнийЧас": self.delivery.actual,
                "курʼєр": self.delivery.courier.name if self.delivery.courier else None,
                "платежі": [(p.kind, p.amount, p.currency, p.time) for p in self.payments],
                "сума": self.total}

    def sum_of(self, kind):
        return sum(p.amount for p in self.payments if p.kind == kind)

    def invariants(self):
        status, courier, done = self.status, self.delivery.courier, self.delivery.actual
        online = self.method != "готівка"
        rules = {
            "Ж1": status not in ("готово", "переданоКурʼєру", "доставлено") or courier is not None,
            "Ж2": status != "доставлено" or done is not None,
            "Ж3": done is None or status == "доставлено",
            "Ж4": status != "скасовано" or courier is None,
            "Ж5": not (online and status not in ("створено", "скасовано")) or self.sum_of("оплата") == self.total,
            "Ж6": not (not online and status == "доставлено") or self.sum_of("оплата") == self.total,
            "Ж7": courier is None or status in ACTIVE,
            "Ж8": status != "створено" or not self.payments,
            "Ж9": status != "оплачено" or online,
        }
        if self.extra:                       # понад завдання: правила, яких бракує для вад В2 і В3
            rules["кратність Платіж.час"] = all(p.time is not None for p in self.payments)
            rules["В7"] = all(p.currency == self.currency for p in self.payments)
        return [name for name, holds in rules.items() if not holds]

    def check(self, label, holds):
        if self.assertions and not holds:
            raise Violation(label)

    # ---------------------------------------------------------------- операції
    def accept(self):
        if not (self.status == "оплачено" or (self.status == "створено" and self.method == "готівка")):
            raise Refusal("П1_можнаГотувати")
        before = self.state()
        self.status = "готується"
        self.check("постумова Q1_готується", self.status == "готується")
        self.check("постумова Q2_безКурʼєра", self.delivery.courier is None)
        self.after(before, {"статус"})

    def assign(self, courier):
        if self.status != "готується":
            raise Refusal("П1_готується")
        if self.delivery.courier is not None:
            raise Refusal("П2_неПризначено")
        if any(d.actual is None for d in courier.deliveries):
            raise Refusal("П3_вільний")
        before = self.state()
        self.delivery.assign(courier)
        self.check("постумова Q1_призначено", self.delivery.courier is courier)
        self.check("постумова Q2_одинАктивний", sum(d.actual is None for d in courier.deliveries) == 1)
        self.after(before, {"курʼєр"})

    def cancel_by_operator(self, reason):
        if self.status not in ("готується", "готово"):
            raise Refusal("П1_готуєтьсяАбоГотово")
        if not reason:
            raise Refusal("П2_причина")
        before = self.state()
        if self.payments:
            amount, currency, time = self.total, self.currency, self.now
            if self.defect == "В2":
                time = None                           # платіж без часу
            if self.defect == "В3":
                currency = "EUR"                      # хибна валюта
            if self.defect == "В3а":
                amount -= 1                           # на 1 грн менше
            self.payments.append(Payment("повернення", amount, currency, time))
        if self.defect == "В1":
            self.delivery.address = self.seller_address      # побічна зміна
        self.delivery.release()
        self.status = "скасовано"
        self.check("постумова Q1_скасовано", self.status == "скасовано")
        self.check("постумова Q2_курʼєраЗвільнено", self.delivery.courier is None)
        self.after(before, {"платежі", "курʼєр", "статус"})

    def after(self, before, frame):
        changed = {key for key, value in self.state().items() if before[key] != value}
        self.check("рамка: змінено " + ", ".join(sorted(changed - frame)), not changed - frame)
        broken = self.invariants()
        self.check("інваріанти " + ", ".join(broken), not broken)

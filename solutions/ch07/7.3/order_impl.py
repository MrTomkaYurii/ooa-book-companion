"""Exercise 7.3-4. An implementation of the class "Order" with assertions from contracts v6 and invariants G1–G9.

Only the operations acceptOrder, acceptAssignment, cancelByOperator are implemented. A refusal by a precondition
is normal behaviour (exception Refusal), while a violation of a postcondition, frame or invariant is an
implementation defect (exception Violation). The assertions flag switches off the assertion checks, not the preconditions.
"""
import copy
import functools

ACTIVE = ("preparing", "ready", "handedToCourier", "delivered")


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
    total, currency, seller_address, created = 225, "UAH", "Khreshchatyk, 10", 720     # time is in minutes of the day

    def __init__(self, method, status="created", assertions=True, defect=None, extra=False):
        self.extra = extra
        self.method, self.status = method, status
        self.assertions, self.defect = assertions, defect
        self.delivery = Delivery("Sichovykh Striltsiv, 21", self.created + 45)
        self.payments = []
        self.now = self.created + 15

    # ---------------------------------------------------------------- assertions
    def state(self):
        """Everything observable — for the frame check."""
        return {"status": self.status, "method": self.method, "address": self.delivery.address,
                "plannedTime": self.delivery.planned, "actualTime": self.delivery.actual,
                "courier": self.delivery.courier.name if self.delivery.courier else None,
                "payments": [(p.kind, p.amount, p.currency, p.time) for p in self.payments],
                "total": self.total}

    def sum_of(self, kind):
        return sum(p.amount for p in self.payments if p.kind == kind)

    def invariants(self):
        status, courier, done = self.status, self.delivery.courier, self.delivery.actual
        online = self.method != "cash"
        rules = {
            "G1": status not in ("ready", "handedToCourier", "delivered") or courier is not None,
            "G2": status != "delivered" or done is not None,
            "G3": done is None or status == "delivered",
            "G4": status != "cancelled" or courier is None,
            "G5": not (online and status not in ("created", "cancelled")) or self.sum_of("payment") == self.total,
            "G6": not (not online and status == "delivered") or self.sum_of("payment") == self.total,
            "G7": courier is None or status in ACTIVE,
            "G8": status != "created" or not self.payments,
            "G9": status != "paid" or online,
        }
        if self.extra:                       # beyond the exercise: rules missing for defects F2 and F3
            rules["multiplicity Payment.time"] = all(p.time is not None for p in self.payments)
            rules["B7"] = all(p.currency == self.currency for p in self.payments)
        return [name for name, holds in rules.items() if not holds]

    def check(self, label, holds):
        if self.assertions and not holds:
            raise Violation(label)

    # ---------------------------------------------------------------- operations
    def accept(self):
        if not (self.status == "paid" or (self.status == "created" and self.method == "cash")):
            raise Refusal("R1_canCook")
        before = self.state()
        self.status = "preparing"
        self.check("postcondition Q1_preparing", self.status == "preparing")
        self.check("postcondition Q2_noCourier", self.delivery.courier is None)
        self.after(before, {"status"})

    def assign(self, courier):
        if self.status != "preparing":
            raise Refusal("R1_preparing")
        if self.delivery.courier is not None:
            raise Refusal("R2_notAssigned")
        if any(d.actual is None for d in courier.deliveries):
            raise Refusal("R3_free")
        before = self.state()
        self.delivery.assign(courier)
        self.check("postcondition Q1_assigned", self.delivery.courier is courier)
        self.check("postcondition Q2_oneActive", sum(d.actual is None for d in courier.deliveries) == 1)
        self.after(before, {"courier"})

    def cancel_by_operator(self, reason):
        if self.status not in ("preparing", "ready"):
            raise Refusal("R1_preparingOrReady")
        if not reason:
            raise Refusal("R2_reason")
        before = self.state()
        if self.payments:
            amount, currency, time = self.total, self.currency, self.now
            if self.defect == "F2":
                time = None                           # a payment without time
            if self.defect == "F3":
                currency = "EUR"                      # wrong currency
            if self.defect == "F3a":
                amount -= 1                           # 1 UAH less
            self.payments.append(Payment("refund", amount, currency, time))
        if self.defect == "F1":
            self.delivery.address = self.seller_address      # side effect
        self.delivery.release()
        self.status = "cancelled"
        self.check("postcondition Q1_cancelled", self.status == "cancelled")
        self.check("postcondition Q2_courierReleased", self.delivery.courier is None)
        self.after(before, {"payments", "courier", "status"})

    def after(self, before, frame):
        changed = {key for key, value in self.state().items() if before[key] != value}
        self.check("frame: changed " + ", ".join(sorted(changed - frame)), not changed - frame)
        broken = self.invariants()
        self.check("invariants " + ", ".join(broken), not broken)

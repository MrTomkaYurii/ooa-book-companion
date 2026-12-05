"""Order life cycle, version 2 (state "ready", deferred event courierPickedUp), exercises 3.3-2 and 3.3-3.

Decision 4 of table 3.20: COMMANDS (user actions that await a reply) with no enabled transition are rejected with
an exception; SIGNALS (messages of external systems and time events) are discarded with a log record.
The completion event is denoted by an empty string, like a transition without a trigger in the model.
"""
from enum import Enum


class OrderStatus(Enum):
    CREATED = "created"
    PAID = "paid"
    PREPARING = "preparing"
    READY = "ready"
    HANDED_TO_COURIER = "handedToCourier"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


S = OrderStatus
COMPLETION = ""
TRANSITIONS = {
    (S.CREATED, "paymentConfirmed"): S.PAID,
    (S.CREATED, "cancel"): S.CANCELLED,
    (S.CREATED, "after(15 min)"): S.CANCELLED,
    (S.PAID, "merchantAccepted"): S.PREPARING,
    (S.PAID, "cancel"): S.CANCELLED,
    (S.PREPARING, ""): S.READY,
    (S.PREPARING, "cancel"): S.CANCELLED,
    (S.READY, "courierPickedUp"): S.HANDED_TO_COURIER,
    (S.READY, "cancel"): S.CANCELLED,
    (S.HANDED_TO_COURIER, "confirmDelivery"): S.DELIVERED,
}
DEFERRED = {S.PREPARING: ("courierPickedUp",)}
COMMANDS = frozenset({"cancel", "merchantAccepted"})


class CommandRejected(Exception):
    """Returned to whoever invoked the command."""


class Order:
    def __init__(self, number, log=None):
        self.number = number
        self.status = S.CREATED
        self.log = log if log is not None else []
        self.deferred = []

    def handle(self, event):
        new_status = TRANSITIONS.get((self.status, event))
        if new_status is not None:
            self.log.append((event, "transition", new_status.value))
            self.status = new_status
            self._recall_deferred()
            return new_status
        if event in DEFERRED.get(self.status, ()):
            self.deferred.append(event)
            self.log.append((event, "deferred", self.status.value))
            return self.status
        if event in COMMANDS:
            self.log.append((event, "rejected", self.status.value))
            raise CommandRejected(f"command «{event}» cannot be executed: the order is in state «{self.status.value}»")
        self.log.append((event, "discarded", self.status.value))
        return self.status

    def _recall_deferred(self):
        if self.deferred and not any(e in DEFERRED.get(self.status, ()) for e in self.deferred):
            queue, self.deferred = self.deferred, []
            for e in queue:
                self.handle(e)

"""Exercise 4.3-6, step 1. order.py from section 2.3, updated to the transition table of the version 4 machine.

The structure is the same as in the original: only states and a transition table (no actions, no deferral).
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
TRANSITIONS = {
    (S.CREATED, "paymentConfirmed"): S.PAID,
    (S.CREATED, "cancel"): S.CANCELLED,
    (S.CREATED, "after(15 min)"): S.CANCELLED,
    (S.PAID, "merchantAccepted"): S.PREPARING,
    (S.PAID, "cancel"): S.CANCELLED,
    (S.PREPARING, "merchantMarkedReady"): S.READY,
    (S.PREPARING, "cancel"): S.CANCELLED,
    (S.READY, "courierPickedUp"): S.HANDED_TO_COURIER,
    (S.READY, "cancel"): S.CANCELLED,
    (S.HANDED_TO_COURIER, "confirmDelivery"): S.DELIVERED,
}


class InvalidTransition(Exception):
    pass


class Order:
    def __init__(self, number):
        self.number = number
        self.status = S.CREATED

    def handle(self, event):
        new_status = TRANSITIONS.get((self.status, event))
        if new_status is None:
            raise InvalidTransition(f"{self.status.value} --{event}-->?")
        self.status = new_status
        return new_status

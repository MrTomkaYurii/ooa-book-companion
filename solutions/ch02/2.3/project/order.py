"""Order life cycle (implementation of the state machine models/order_states.puml).

The TRANSITIONS table is the only place where the code defines the allowed transitions; the model pipeline
(ci/model_ci.py) compares it with the PlantUML state machine.
"""
from enum import Enum


class OrderStatus(Enum):
    CREATED = "created"
    PAID = "paid"
    PREPARING = "preparing"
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
    (S.PREPARING, "courierPickedUp"): S.HANDED_TO_COURIER,
    (S.PREPARING, "cancel"): S.CANCELLED,  # product owner's decision, also added to the model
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

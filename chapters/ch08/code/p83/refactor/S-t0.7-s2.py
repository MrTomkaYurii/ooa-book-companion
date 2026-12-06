"""Section 8.2. A Python implementation of design v2 (section 8.1) of the delivery platform.

Responsibility assignment follows design_v2_grasp.grasp: use case controllers delegate to the aggregate root Order;
objects are created by the classes that contain or record them; time, numbers, storage and the provider are invented
classes. Preconditions of the contracts (contracts_v6.ct) are checked in the methods of the expert classes and are
part of the behaviour: a violation raises OperationRefused with the names of all false preconditions (as in the
analysis model, section 7.3).
Postconditions and invariants are in checks.py; they are switched on by flags and are not part of the implementation.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from enum import Enum

import checks


class Status(Enum):
    created = "created"
    paid = "paid"
    preparing = "preparing"
    ready = "ready"
    handedToCourier = "handedToCourier"
    delivered = "delivered"
    cancelled = "cancelled"


class PaymentMethod(Enum):
    card = "card"
    cash = "cash"
    wallet = "wallet"


class Kind(Enum):
    payment = "payment"
    refund = "refund"


class OperationRefused(Exception):
    """Preconditions of a system operation are violated; names are the false preconditions."""

    def __init__(self, names):
        super().__init__(", ".join(names))
        self.names = list(names)


def refuse_if(checks_list):
    """checks_list — a list of (name, condition); raises with the names of all false preconditions."""
    false_names = [n for n, ok in checks_list if not ok]
    if false_names:
        raise OperationRefused(false_names)


# ------------------------------------------------------------------------------- value objects
@dataclass(frozen=True)
class Money:
    total: float
    currency: str


@dataclass(frozen=True)
class Address:
    city: str
    street: str
    building: str


# ------------------------------------------------------------------------------- invented classes
class Clock:
    """Indirection between the model and system time (subsection 8.1.4, table 8.7); controlled in tests."""

    def __init__(self, start="2026-11-28T12:00", step_min=5):
        self.current = dt.datetime.fromisoformat(start)
        self.step = dt.timedelta(minutes=step_min)

    def now(self):
        return self.current.strftime("%Y-%m-%dT%H:%M")

    def in_minutes(self, minutes):
        return (self.current + dt.timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M")

    def operation_step(self):
        self.current += self.step


class NumberGenerator:
    def __init__(self):
        self.number_counter = 0
        self.code_counter = 0

    def new_number(self):
        self.number_counter += 1
        return f"O-{self.number_counter:04d}"

    def new_code(self):
        self.code_counter += 1
        return f"{(4821 + 1379 * self.code_counter) % 10000:04d}"


class OrderRepository:
    def __init__(self):
        self.orders = []

    def save(self, o):
        if o not in self.orders:
            self.orders.append(o)


class PaymentGateway:
    """Provider adapter (Protected Variations); in tests it only logs the requests."""

    def __init__(self):
        self.log = []

    def initiate_payment(self, o):
        self.log.append(("payment", o.number))

    def refund_money(self, o):
        self.log.append(("refund", o.number))


# ------------------------------------------------------------------------------- domain
@dataclass(eq=False)
class Product:
    name: str
    price: Money
    merchant: "Merchant" = None


@dataclass(eq=False)
class Merchant:
    name: str
    min_order: Money
    products: list = field(default_factory=list)

    def check_min_order(self, items):
        return sum(t.price.total * q for t, q in items) >= self.min_order.total


@dataclass(eq=False)
class Courier:
    name: str
    deliveries: list = field(default_factory=list)

    def free(self):
        return all(d.actual_time is not None for d in self.deliveries)


@dataclass(eq=False)
class OrderItem:
    product: Product
    qty: int
    price: Money = None

    def fix_price(self):
        self.price = self.product.price

    def subtotal(self):
        return self.price.total * self.qty


@dataclass(eq=False)
class Delivery:
    address: Address
    planned_time: str
    courier: Courier = None
    actual_time: str = None

    def assign(self, courier):
        self.courier = courier
        courier.deliveries.append(self)

    def release_courier(self):
        if self.courier is not None:
            self.courier.deliveries.remove(self)
        self.courier = None

    def complete(self, time):
        self.actual_time = time


@dataclass(eq=False)
class Payment:
    kind: Kind
    amount: Money
    time: str


class OrderState:
    def transition(self, order, next_state):
        raise OperationRefused([("R1_invalidTransition", True)])


class CreatedState(OrderState):
    def transition(self, order, next_state):
        if next_state == "paid":
            order.status = Status.paid
            return
        if next_state == "cancelled":
            order.status = Status.cancelled
            return
        raise OperationRefused([("R1_invalidTransition", True)])


class PaidState(OrderState):
    def transition(self, order, next_state):
        if next_state == "preparing":
            order.status = Status.preparing
            return
        if next_state == "cancelled":
            order.status = Status.cancelled
            return
        raise OperationRefused([("R1_invalidTransition", True)])


class PreparingState(OrderState):
    def transition(self, order, next_state):
        if next_state == "ready":
            order.status = Status.ready
            return
        if next_state == "cancelled":
            order.status = Status.cancelled
            return
        raise OperationRefused([("R1_invalidTransition", True)])


class ReadyState(OrderState):
    def transition(self, order, next_state):
        if next_state == "handedToCourier":
            order.status = Status.handedToCourier
            return
        if next_state == "cancelled":
            order.status = Status.cancelled
            return
        raise OperationRefused([("R1_invalidTransition", True)])


class HandedToCourierState(OrderState):
    def transition(self, order, next_state):
        if next_state == "delivered":
            order.status = Status.delivered
            return
        if next_state == "cancelled":
            order.status = Status.cancelled
            return
        raise OperationRefused([("R1_invalidTransition", True)])


class DeliveredState(OrderState):
    def transition(self, order, next_state):
        raise OperationRefused([("R1_invalidTransition", True)])


class CancelledState(OrderState):
    def transition(self, order, next_state):
        raise OperationRefused([("R1_invalidTransition", True)])


class Order:
    """Aggregate root: all changes of items, delivery and payments go through its methods (Expert, 8.1)."""

    def __init__(self, customer, merchant, method, clock, generator):
        self.customer = customer
        self.merchant = merchant
        self.payment_method = method
        self.status = Status.created
        self.clock = clock
        self.number = generator.new_number()
        self.code = generator.new_code()
        self.created_at = clock.now()
        self.items = []
        self.payments = []
        self.delivery = None
        self._state = CreatedState()

    # --- knowing
    def total_value(self):
        return sum(i.subtotal() for i in self.items)

    def currency(self):
        return self.merchant.min_order.currency

    def online(self):
        return self.payment_method != PaymentMethod.cash

    # --- construction (called by the creator, Customer)
    def add_item(self, product, qty):
        i = OrderItem(product, qty)
        i.fix_price()
        self.items.append(i)

    def assign_delivery(self, address):
        self.delivery = Delivery(address, self.clock.in_minutes(45))

    def _add_payment(self, kind):
        p = Payment(kind, Money(self.total_value(), self.currency()), self.clock.now())
        self.payments.append(p)
        return p

    # --- transitions of the state machine (section 6.3)
    def check_payable(self):
        refuse_if([("R1_created", self.status == Status.created), ("R2_online", self.online())])

    def register_payment(self, amount):
        refuse_if([("R1_created", self.status == Status.created), ("R2_online", self.online()),
                      ("R3_fullAmount", amount == self.total_value())])
        self._add_payment(Kind.payment)
        self._state.transition(self, "paid")
        self._state = PaidState()

    def check_awaiting_payment(self, reason):
        refuse_if([("R1_created", self.status == Status.created), ("R2_reason", len(reason) > 0)])

    def cancel_on_timeout(self):
        refuse_if([("R1_created", self.status == Status.created), ("R2_online", self.online())])
        self._state.transition(self, "cancelled")
        self._state = CancelledState()

    def accept(self):
        refuse_if([("R1_canCook", self.status == Status.paid or
                       (self.status == Status.created and self.payment_method == PaymentMethod.cash))])
        self._state.transition(self, "preparing")
        self._state = PreparingState()

    def assign_courier(self, courier):
        refuse_if([("R1_preparing", self.status == Status.preparing),
                      ("R2_notAssigned", self.delivery.courier is None), ("R3_free", courier.free())])
        self.delivery.assign(courier)

    def check_assignment(self, courier, known):
        refuse_if([("P0_preparing", self.status == Status.preparing),
                      ("R1_notAssigned", self.delivery.courier is None), ("R2_knownCourier", courier in known)])

    def mark_ready(self):
        refuse_if([("R1_preparing", self.status == Status.preparing),
                      ("R2_courierAssigned", self.delivery.courier is not None)])
        self._state.transition(self, "ready")
        self._state = ReadyState()

    def hand_over(self, courier, code):
        refuse_if([("R1_ready", self.status == Status.ready), ("R2_ownCourier", self.delivery.courier is courier),
                      ("R3_code", self.code == code)])
        self._state.transition(self, "handedToCourier")
        self._state = HandedToCourierState()

    def confirm_delivery(self, code):
        refuse_if([("R1_handedOver", self.status == Status.handedToCourier), ("R2_code", self.code == code)])
        self.delivery.complete(self.clock.now())
        if self.payment_method == PaymentMethod.cash:
            self._add_payment(Kind.payment)
        self._state.transition(self, "delivered")
        self._state = DeliveredState()

    def cancel(self):
        refuse_if([("R1_customerMayCancel", self.status in (Status.created, Status.paid))])
        if self.status == Status.paid:
            self._add_payment(Kind.refund)
        self._state.transition(self, "cancelled")
        self._state = CancelledState()

    def cancel_by_operator(self, reason):
        refuse_if([("R1_preparingOrReady", self.status in (Status.preparing, Status.ready)),
                      ("R2_reason", len(reason) > 0)])
        if self.payments:
            self._add_payment(Kind.refund)
        self.delivery.release_courier()
        self._state.transition(self, "cancelled")
        self._state = CancelledState()


@dataclass(eq=False)
class Customer:
    name: str
    order: list = field(default_factory=list)

    def place(self, merchant, items, address, method, clock, generator):
        """Creator of the order (table 8.6); the minimum amount is checked by Merchant (Expert)."""
        refuse_if([("R1_notEmpty", len(items) > 0),
                      ("R2_oneMerchant", all(t.merchant is merchant for t, _ in items)),
                      ("R3_positiveQty", all(q > 0 for _, q in items)),
                      ("R4_minOrder", merchant.check_min_order(items))])
        o = Order(self, merchant, method, clock, generator)
        for t, q in items:
            o.add_item(t, q)
        o.assign_delivery(address)
        self.order.append(o)
        return o


# ------------------------------------------------------------------------------- controllers (application layer)
class System:
    """Shared services and use case controllers; every system operation is a method of a controller."""

    def __init__(self, couriers, clock=None):
        self.clock = clock or Clock()
        self.generator = NumberGenerator()
        self.repository = OrderRepository()
        self.gateway = PaymentGateway()
        self.couriers = couriers
        self.checkout = CheckoutController(self)
        self.payment = PaymentController(self)
        self.kitchen = KitchenController(self)
        self.delivery = DeliveryController(self)
        self.cancellation = CancellationController(self)

    def execute(self, operation, *arguments):
        """Wrapper of a system operation: postconditions and invariants (checks.py) when on; a step of the clock."""
        pre = checks.snapshot_before(self, operation, arguments)
        result = operation(*arguments)
        checks.after(self, operation.__name__, arguments, pre, result)
        self.clock.operation_step()
        return result


class CheckoutController:
    def __init__(self, s):
        self.s = s

    def place_order(self, customer, merchant, items, address, method):
        o = customer.place(merchant, items, address, method, self.s.clock, self.s.generator)
        self.s.repository.save(o)
        return o

    def pay_order(self, o):
        o.check_payable()
        self.s.gateway.initiate_payment(o)


class PaymentController:
    def __init__(self, s):
        self.s = s

    def payment_confirmed(self, o, amount):
        o.register_payment(amount)

    def payment_declined(self, o, reason):
        o.check_awaiting_payment(reason)

    def cancel_unpaid(self, o):
        o.cancel_on_timeout()


class KitchenController:
    def __init__(self, s):
        self.s = s

    def accept_order(self, o):
        o.accept()

    def mark_ready(self, o):
        o.mark_ready()


class DeliveryController:
    def __init__(self, s):
        self.s = s

    def accept_assignment(self, o, courier):
        o.assign_courier(courier)

    def reject_assignment(self, o, courier):
        o.check_assignment(courier, self.s.couriers)

    def pick_up_order(self, o, courier, code):
        o.hand_over(courier, code)

    def confirm_delivery(self, o, code):
        o.confirm_delivery(code)


class CancellationController:
    def __init__(self, s):
        self.s = s

    def cancel_order(self, o):
        o.cancel()
        if o.payments and o.payments[-1].kind == Kind.refund:
            self.s.gateway.refund_money(o)

    def cancel_by_operator(self, o, reason):
        o.cancel_by_operator(reason)
        if o.payments and o.payments[-1].kind == Kind.refund:
            self.s.gateway.refund_money(o)

"""Exercise 1.4-3. The UC1 code (chapters/ch01/code/p14/v2/uc1.py) + the system operation cancel_order (UC5).

What is new compared with v2 is marked with a "UC5" comment. Contract item codes (contract_uc5.txt) are in comments and test names.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Protocol


class PreconditionViolation(Exception):
    pass


@dataclass(frozen=True)
class Money:
    kopiykas: int
    currency: str = "UAH"

    def plus(self, other: "Money") -> "Money":
        if other.currency != self.currency:
            raise ValueError("different currencies")
        return Money(self.kopiykas + other.kopiykas, self.currency)

    def multiply(self, n: int) -> "Money":
        return Money(self.kopiykas * n, self.currency)


class OrderStatus(Enum):
    CREATED = "created"
    PAID = "paid"
    CANCELLED = "cancelled"


@dataclass
class Product:
    id: str
    name: str
    price: Money
    merchant_id: str


@dataclass
class Merchant:
    id: str
    name: str
    min_order: Money


class Customer:                                                    # UC5: needed for P3 (bonuses)
    def __init__(self, id: str, name: str, phone: str = "", bonuses: int = 0):
        self._id, self._name, self._phone, self._bonuses = id, name, phone, bonuses

    id = property(lambda self: self._id)
    name = property(lambda self: self._name)
    phone = property(lambda self: self._phone)
    bonuses = property(lambda self: self._bonuses)

    def add_bonuses(self, qty: int) -> None:          # Information expert: the customer knows their balance
        if qty < 0:
            raise PreconditionViolation("the number of bonuses cannot be negative")
        self._bonuses += qty


class Reimbursement(Protocol):                                    # UC5: common interface of P2/P3 (Polymorphism)
    def apply(self, customer: "Customer") -> None: ...


@dataclass(frozen=True)
class Refund:                                          # UC5, P2
    amount: Money
    card_mask: str

    def apply(self, customer: "Customer") -> None:
        """The payment gateway refunds the card (outside this fragment); the customer's state does not change."""


@dataclass(frozen=True)
class Compensation:                                               # UC5, P3
    bonuses: int
    customer_id: str

    def apply(self, customer: "Customer") -> None:
        customer.add_bonuses(self.bonuses)                                    # P3


class Payment(ABC):                                               # UC5: Polymorphism instead of branching on the method
    def __init__(self, amount: Money):
        self._amount = amount

    amount = property(lambda self: self._amount)

    @abstractmethod
    def reimburse(self, customer_id: str) -> "Reimbursement":
        """Creates the reimbursement of the right kind (Creator: the payment has all its data)."""


class CardPayment(Payment):
    def __init__(self, amount: Money, mask: str):
        super().__init__(amount)
        self._mask = mask

    def reimburse(self, customer_id: str) -> Refund:
        return Refund(self._amount, self._mask)                         # P2


class CashPayment(Payment):
    def reimburse(self, customer_id: str) -> Compensation:
        return Compensation(self._amount.kopiykas // 100, customer_id)               # P3: whole hryvnias


@dataclass(frozen=True)
class OrderItem:
    product_id: str
    qty: int
    price: Money                      # historical price at the time of ordering

    def subtotal(self) -> Money:
        return self.price.multiply(self.qty)


class Order:
    def __init__(self, number: str, customer_id: str, merchant_id: str):
        self._number = number
        self._customer_id = customer_id
        self._merchant_id = merchant_id
        self._status: OrderStatus | None = None     # no status before placing
        self._items: list[OrderItem] = []
        self._payment: Payment | None = None                                     # UC5
        self._courier_id: str | None = None                                     # UC5
        self._cancellation_reason: str | None = None                            # UC5
        self._reimbursement: Reimbursement | None = None       # UC5

    number = property(lambda self: self._number)
    customer_id = property(lambda self: self._customer_id)
    merchant_id = property(lambda self: self._merchant_id)
    status = property(lambda self: self._status)
    items = property(lambda self: tuple(self._items))
    payment = property(lambda self: self._payment)
    courier_id = property(lambda self: self._courier_id)
    cancellation_reason = property(lambda self: self._cancellation_reason)
    reimbursement = property(lambda self: self._reimbursement)

    def add(self, product: Product, qty: int) -> None:
        if self._status is not None:
            raise PreconditionViolation("the order has already been placed")
        if qty <= 0:
            raise PreconditionViolation(f"quantity must be positive: {qty}")
        if product.merchant_id != self._merchant_id:
            raise PreconditionViolation(f"product “{product.name}” does not belong to merchant {self._merchant_id}")
        self._items.append(OrderItem(product.id, qty, product.price))

    def place(self, min_order: Money) -> None:
        if not self._items:
            raise PreconditionViolation("an order must contain at least one item")
        if self.total().kopiykas < min_order.kopiykas:                       # R5 (new)
            raise PreconditionViolation("the order total is below the merchant's minimum")
        self._status = OrderStatus.CREATED

    def total(self) -> Money:
        s = Money(0)
        for it in self._items:
            s = s.plus(it.subtotal())
        return s

    # ---- UC5 and the operations its state depends on ----
    def mark_paid(self, payment: Payment) -> None:
        if self._status is not OrderStatus.CREATED:
            raise PreconditionViolation("only a created order can be paid")
        self._payment = payment
        self._status = OrderStatus.PAID

    def assign_courier(self, courier_id: str) -> None:
        self._courier_id = courier_id

    def cancel(self, reason: str) -> "Reimbursement | None":
        """Information expert: the order knows its status, payment and courier. All checks first, then the changes."""
        if self._status not in (OrderStatus.CREATED, OrderStatus.PAID):   # R3
            raise PreconditionViolation(f"only a created or paid order can be cancelled, not {self._status}")
        if not reason.strip():                                                           # R4
            raise PreconditionViolation("a cancellation reason is required")
        reimbursement = (self._payment.reimburse(self._customer_id)                     # P2 / P3
                         if self._status is OrderStatus.PAID else None)
        self._status = OrderStatus.CANCELLED                                         # P1
        self._cancellation_reason = reason
        self._courier_id = None                                                            # P4
        self._reimbursement = reimbursement
        return reimbursement                                                              # P5: items do not change


class Catalog:
    def __init__(self, products: list[Product]):
        self._products = {t.id: t for t in products}

    def find_product(self, product_id: str) -> Product:
        if product_id not in self._products:
            raise PreconditionViolation(f"product {product_id} is not in the catalogue")
        return self._products[product_id]


class MerchantRepository:
    def __init__(self, merchants: list[Merchant]):
        self._merchants = {it.id: it for it in merchants}

    def find_merchant(self, merchant_id: str) -> Merchant:
        if merchant_id not in self._merchants:
            raise PreconditionViolation(f"merchant {merchant_id} is not registered")
        return self._merchants[merchant_id]


class CustomerRepository:                                       # UC5: Pure fabrication
    def __init__(self, customers: list[Customer]):
        self._customers = {c.id: c for c in customers}

    def find_customer(self, customer_id: str) -> Customer:
        if customer_id not in self._customers:
            raise PreconditionViolation(f"customer {customer_id} is not registered")
        return self._customers[customer_id]


class OrderRepository:
    def __init__(self):
        self._records: dict[str, Order] = {}
        self._counter = 1023

    def next_number(self) -> str:
        self._counter += 1
        return str(self._counter)

    def save(self, o: Order) -> None:
        self._records[o.number] = o

    def find(self, number: str) -> Order:                  # UC5
        if number not in self._records:
            raise PreconditionViolation(f"order {number} does not exist")                    # R1
        return self._records[number]


class CheckoutController:
    """Controller of the system operation (GRASP Controller): receives the event from the interface and delegates it."""

    def __init__(self, catalog: Catalog, orders: OrderRepository, merchants: MerchantRepository):
        self._catalog = catalog
        self._orders = orders
        self._merchants = merchants

    def place_order(self, customer_id: str, merchant_id: str,
                            lines: list[tuple[str, int]]) -> Order:
        if not lines:
            raise PreconditionViolation("the cart is empty")
        o = Order(self._orders.next_number(), customer_id, merchant_id)
        for product_id, qty in lines:
            o.add(self._catalog.find_product(product_id), qty)
        o.place(self._merchants.find_merchant(merchant_id).min_order)
        self._orders.save(o)
        return o


class CancellationController:
    """UC5. Use-case controller: checks R1–R2, delegates to Order, credits bonuses to the customer (P3)."""

    def __init__(self, orders: OrderRepository, customers: CustomerRepository):
        self._orders = orders
        self._customers = customers

    def cancel_order(self, customer_id: str, number: str, reason: str) -> "Reimbursement | None":
        o = self._orders.find(number)                                                 # R1
        if o.customer_id != customer_id:                                                       # R2
            raise PreconditionViolation("only the customer who placed the order can cancel it")
        customer = self._customers.find_customer(customer_id)       # before changes: a failed lookup leaves no half-cancelled state
        reimbursement = o.cancel(reason)
        if reimbursement is not None:
            reimbursement.apply(customer)                   # Polymorphism: no branching on the reimbursement kind
        return reimbursement

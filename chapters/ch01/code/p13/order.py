"""Section 1.3. A case-study fragment in Python 3.12+ (dataclass, Protocol, Enum, match)."""
import sys
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Protocol


@dataclass(frozen=True)
class Money:                                   # data type: immutable, equality by value
    kopiykas: int
    currency: str = "UAH"

    def plus(self, other: "Money") -> "Money":
        if other.currency != self.currency:
            raise ValueError("different currencies")
        return Money(self.kopiykas + other.kopiykas, self.currency)

    def minus(self, other: "Money") -> "Money":
        return self.plus(Money(-other.kopiykas, other.currency))

    def multiply(self, n: int) -> "Money":
        return Money(self.kopiykas * n, self.currency)

    def share(self, percent: int) -> "Money":
        return Money(self.kopiykas * percent // 100, self.currency)

    def __str__(self) -> str:
        return f"{self.kopiykas // 100}.{self.kopiykas % 100:02d} {self.currency}"


ZERO = Money(0)


class OrderStatus(Enum):
    DRAFT = auto()
    PLACED = auto()
    PAID = auto()


class DiscountRule(Protocol):               # open hierarchy: structural subtyping
    def discount(self, total: Money) -> Money: ...


@dataclass(frozen=True)
class ThresholdDiscount:
    threshold: Money
    percent: int

    def discount(self, total: Money) -> Money:
        return total.share(self.percent) if total.kopiykas >= self.threshold.kopiykas else ZERO


class NoDiscount:
    def discount(self, total: Money) -> Money:
        return ZERO


# closed hierarchy: a sum type of three variants
@dataclass(frozen=True)
class Card:
    mask: str


@dataclass(frozen=True)
class Cash:
    pass


@dataclass(frozen=True)
class LoyaltyPoints:
    qty: int


type Payment = Card | Cash | LoyaltyPoints


def describe(payment: Payment) -> str:
    match payment:
        case Card(mask):
            return f"card {mask}"
        case Cash():
            return "cash to the courier"
        case LoyaltyPoints(qty):
            return f"{qty} points"


def can_refund(payment: Payment) -> bool:
    return not isinstance(payment, Cash)


@dataclass(frozen=True)
class Item:
    name: str
    price: Money
    qty: int


class Order:
    def __init__(self, number: str):
        self._number = number
        self._items: list[Item] = []
        self._status = OrderStatus.DRAFT

    def add(self, it: Item) -> None:
        if self._status is not OrderStatus.DRAFT:
            raise RuntimeError("the order has already been placed")
        self._items.append(it)

    def place(self) -> None:
        if not self._items:
            raise RuntimeError("empty order")
        self._status = OrderStatus.PLACED

    def total(self) -> Money:
        s = ZERO
        for it in self._items:
            s = s.plus(it.price.multiply(it.qty))
        return s

    def amount_due(self, rule: DiscountRule) -> Money:
        s = self.total()
        return s.minus(rule.discount(s))


def yes_no(b: bool) -> str:
    return "yes" if b else "no"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    order = Order("1024")
    order.add(Item("Borshch", Money(15000), 2))
    order.add(Item("Pampushky", Money(8500), 1))
    order.place()
    print(f"Total: {order.total()}")
    print(f"Amount due (threshold discount): {order.amount_due(ThresholdDiscount(Money(30000), 10))}")
    print(f"Amount due (no discount): {order.amount_due(NoDiscount())}")
    try:
        order.add(Item("Uzvar", Money(4000), 1))
        print("Change after placing: allowed")
    except RuntimeError:
        print("Change after placing: rejected")
    for p in (Card("**** 4242"), Cash(), LoyaltyPoints(500)):
        print(f"{describe(p)} | refund: {yes_no(can_refund(p))}")
    print(f"Money equal by value: {yes_no(Money(100) == Money(100))}")

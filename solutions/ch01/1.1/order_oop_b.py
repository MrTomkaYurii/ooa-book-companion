"""Change B (order weight) in the object version: data and behaviour combined in classes; rules are polymorphic objects."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from decimal import Decimal


@dataclass(frozen=True)
class Money:                                       # value object: immutable, no identity
    total: Decimal
    currency: str = "UAH"

    def __add__(self, other: "Money") -> "Money":
        if other.currency != self.currency:
            raise ValueError("Cannot add amounts in different currencies")
        return Money(self.total + other.total, self.currency)

    def __sub__(self, other: "Money") -> "Money":
        return self + Money(-other.total, other.currency)

    def multiply(self, k) -> "Money":
        return Money((self.total * Decimal(k)).quantize(Decimal("0.01")), self.currency)


ZERO = Money(Decimal("0"))


@dataclass(frozen=True)
class OrderItem:
    name: str
    price: Money
    qty: int
    weight_g: int = 0                                 # change B: new field

    def subtotal(self) -> Money:
        return self.price.multiply(self.qty)

    def weight(self) -> int:                          # change B: new method
        return self.weight_g * self.qty


class DiscountRule(ABC):                          # abstraction: "what", not "how"
    @abstractmethod
    def discount(self, total: Money) -> Money: ...


class ThresholdDiscount(DiscountRule):
    def __init__(self, threshold: Money, share: Decimal):
        self._threshold, self._share = threshold, share   # encapsulation of the rule parameters

    def discount(self, total: Money) -> Money:
        return total.multiply(self._share) if total.total >= self._threshold.total else ZERO


class NoDiscount(DiscountRule):
    def discount(self, total: Money) -> Money:
        return ZERO


@dataclass
class Order:                                  # entity: has identity and state
    number: str
    pickup: bool = False
    items: list = field(default_factory=list)

    def add(self, item: OrderItem) -> None:
        if item.qty <= 0:
            raise ValueError("Quantity must be positive")   # the object itself guards the invariant
        self.items.append(item)

    def total(self) -> Money:                       # a derived value, not a stored field
        acc = ZERO
        for it in self.items:
            acc = acc + it.subtotal()
        return acc

    def weight(self) -> int:                          # change B: new method
        return sum(it.weight() for it in self.items)

    def amount_due(self, rule: DiscountRule, delivery: Money, free_threshold: Money) -> Money:
        after_discount = self.total() - rule.discount(self.total())   # polymorphic call
        if self.pickup or after_discount.total >= free_threshold.total:
            return after_discount
        return after_discount + delivery

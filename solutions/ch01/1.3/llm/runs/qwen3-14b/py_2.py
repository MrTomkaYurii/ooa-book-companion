from enum import Enum
from typing import List, Optional, Protocol, runtime_checkable


class OrderStatus(Enum):
    DRAFT = "DRAFT"
    PLACED = "PLACED"
    PAID = "PAID"


class Money:
    def __init__(self, kopiykas: int, currency: str = "UAH"):
        self._kopiykas = kopiykas
        self._currency = currency

    @property
    def kopiykas(self) -> int:
        return self._kopiykas

    @property
    def currency(self) -> str:
        return self._currency

    def plus(self, other: "Money") -> "Money":
        if self.currency != other.currency:
            raise ValueError("Cannot add different currencies")
        return Money(self.kopiykas + other.kopiykas, self.currency)

    def minus(self, other: "Money") -> "Money":
        if self.currency != other.currency:
            raise ValueError("Cannot subtract different currencies")
        return Money(self.kopiykas - other.kopiykas, self.currency)

    def multiply(self, n: int) -> "Money":
        return Money(self.kopiykas * n, self.currency)

    def share(self, percent: int) -> "Money":
        return Money(self.kopiykas * percent // 100, self.currency)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Money):
            return False
        return self.kopiykas == other.kopiykas and self.currency == other.currency

    def __repr__(self) -> str:
        return f"Money({self.kopiykas} {self.currency})"


class Item:
    def __init__(self, name: str, price: Money, qty: int):
        self.name = name
        self.price = price
        self.qty = qty

    def __repr__(self) -> str:
        return f"Item(name='{self.name}', price={self.price}, qty={self.qty})"


class Order:
    def __init__(self, number: str):
        self.number = number
        self.status = OrderStatus.DRAFT
        self.items: List[Item] = []

    def add(self, it: Item) -> None:
        if self.status == OrderStatus.PLACED:
            raise ValueError("Cannot add item after order is placed")
        self.items.append(it)

    def place(self) -> None:
        self.status = OrderStatus.PLACED

    def total(self) -> Money:
        return sum(item.price.multiply(item.qty) for item in self.items).plus(Money(0))

    def amount_due(self, r: "DiscountRule") -> Money:
        return self.total().minus(r.discount(self.total()))

    def __repr__(self) -> str:
        return f"Order(number='{self.number}', status={self.status}, items={self.items})"


@runtime_checkable
class DiscountRule(Protocol):
    def discount(self, total: Money) -> Money:
        pass


class ThresholdDiscount(DiscountRule):
    def __init__(self, threshold: Money, percent: int):
        self.threshold = threshold
        self.percent = percent

    def discount(self, total: Money) -> Money:
        if total.kopiykas >= self.threshold.kopiykas:
            return total.share(self.percent)
        return Money(0)

    def __repr__(self) -> str:
        return f"ThresholdDiscount(threshold={self.threshold}, percent={self.percent})"


class NoDiscount(DiscountRule):
    def discount(self, total: Money) -> Money:
        return Money(0)

    def __repr__(self) -> str:
        return "NoDiscount()"


class Payment:
    pass


class Card(Payment):
    def __init__(self, mask: str):
        self.mask = mask

    def __repr__(self) -> str:
        return f"Card(mask='{self.mask}')"


class Cash(Payment):
    def __repr__(self) -> str:
        return "Cash()"


class LoyaltyPoints(Payment):
    def __init__(self, qty: int):
        self.qty = qty

    def __repr__(self) -> str:
        return f"LoyaltyPoints(qty={self.qty})"


def describe(payment: Payment) -> str:
    if isinstance(payment, Card):
        return f"Card ending with {payment.mask[-4:]}"
    elif isinstance(payment, Cash):
        return "Cash payment"
    elif isinstance(payment, LoyaltyPoints):
        return f"{payment.qty} loyalty points"
    else:
        raise ValueError("Unknown payment type")


def can_refund(payment: Payment) -> bool:
    if isinstance(payment, Cash):
        return False
    return True


def main():
    # Create items
    borshch = Item("Borshch", Money(15000), 2)  # 150.00
    pampushky = Item("Pampushky", Money(8500), 1)  # 85.00

    # Create order
    order = Order("1024")
    order.add(borshch)
    order.add(pampushky)

    # Place order
    order.place()

    # Total
    print("Total:", order.total())

    # Discount rule
    discount_rule_10_percent = ThresholdDiscount(Money(30000), 10)  # 10% discount over 300.00
    discount_rule_no_discount = NoDiscount()

    # Amount due
    print("Amount due with 10% discount:", order.amount_due(discount_rule_10_percent))
    print("Amount due with no discount:", order.amount_due(discount_rule_no_discount))

    # Try to add an item after placing (should fail)
    try:
        order.add(Item("Vinegar", Money(500), 1))
    except ValueError as e:
        print("Error adding item after placing:", e)

    # Describe and refund check
    card_payment = Card("****4242")
    cash_payment = Cash()
    loyalty_points = LoyaltyPoints(500)

    print("Description of card payment:", describe(card_payment))
    print("Can refund card payment:", can_refund(card_payment))

    print("Description of cash payment:", describe(cash_payment))
    print("Can refund cash payment:", can_refund(cash_payment))

    print("Description of loyalty points:", describe(loyalty_points))
    print("Can refund loyalty points:", can_refund(loyalty_points))

    # Equality check
    print("Money(100) == Money(100):", Money(100) == Money(100))


if __name__ == "__main__":
    main()

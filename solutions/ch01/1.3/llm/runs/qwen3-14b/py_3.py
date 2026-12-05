from typing import List, Optional, Union, Protocol
from dataclasses import dataclass
from enum import Enum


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
            raise ValueError("Currencies must match")
        return Money(self.kopiykas + other.kopiykas, self.currency)

    def minus(self, other: "Money") -> "Money":
        if self.currency != other.currency:
            raise ValueError("Currencies must match")
        return Money(self.kopiykas - other.kopiykas, self.currency)

    def multiply(self, n: int) -> "Money":
        return Money(self.kopiykas * n, self.currency)

    def share(self, percent: int) -> "Money":
        return Money((self.kopiykas * percent) // 100, self.currency)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Money):
            return False
        return self.kopiykas == other.kopiykas and self.currency == other.currency

    def __repr__(self):
        return f"Money(kopiykas={self.kopiykas}, currency='{self.currency}')"


class OrderStatus(Enum):
    DRAFT = 1
    PLACED = 2
    PAID = 3


class Item:
    def __init__(self, name: str, price: Money, qty: int):
        self.name = name
        self.price = price
        self.qty = qty

    def __repr__(self):
        return f"Item(name='{self.name}', price={self.price}, qty={self.qty})"


class DiscountRule(Protocol):
    def discount(self, total: Money) -> Money:
        pass


class NoDiscount:
    def discount(self, total: Money) -> Money:
        return Money(0, total.currency)


class ThresholdDiscount:
    def __init__(self, threshold: Money, percent: int):
        self.threshold = threshold
        self.percent = percent

    def discount(self, total: Money) -> Money:
        if total.kopiykas >= self.threshold.kopiykas:
            return total.share(self.percent)
        return Money(0, total.currency)


class Order:
    def __init__(self, number: str):
        self.number = number
        self.status = OrderStatus.DRAFT
        self.items: List[Item] = []
        self._total_cache: Optional[Money] = None

    def add(self, it: Item) -> None:
        if self.status != OrderStatus.DRAFT:
            raise ValueError("Cannot add items after order is placed")
        self.items.append(it)
        self._total_cache = None

    def place(self) -> None:
        self.status = OrderStatus.PLACED
        self._total_cache = None

    def total(self) -> Money:
        if self._total_cache is None:
            total = Money(0)
            for item in self.items:
                total = total.plus(item.price.multiply(item.qty))
            self._total_cache = total
        return self._total_cache

    def amount_due(self, r: DiscountRule) -> Money:
        if self.status != OrderStatus.PLACED:
            raise ValueError("Cannot calculate amount due before placing order")
        total = self.total()
        discount = r.discount(total)
        return total.minus(discount)

    def __repr__(self):
        return f"Order(number='{self.number}', status={self.status}, items={self.items})"


class Payment(Protocol):
    pass


class Card:
    def __init__(self, mask: str):
        self.mask = mask

    def __repr__(self):
        return f"Card(mask='{self.mask}')"


class Cash:
    def __repr__(self):
        return "Cash()"


class LoyaltyPoints:
    def __init__(self, qty: int):
        self.qty = qty

    def __repr__(self):
        return f"LoyaltyPoints(qty={self.qty})"


def describe(payment: Payment) -> str:
    if isinstance(payment, Card):
        return f"Card ending with {payment.mask[-4:]}"
    elif isinstance(payment, Cash):
        return "Cash payment"
    elif isinstance(payment, LoyaltyPoints):
        return f"{payment.qty} loyalty points"
    else:
        raise TypeError("Unknown payment type")


def can_refund(payment: Payment) -> bool:
    if isinstance(payment, Cash):
        return False
    return True


def main():
    # Create items
    borshch = Item("Borshch", Money(15000), 2)  # 150.00 UAH
    pampushky = Item("Pampushky", Money(8500), 1)  # 85.00 UAH

    # Create order
    order = Order("1024")
    order.add(borshch)
    order.add(pampushky)
    order.place()

    # Print total
    print(f"Total: {order.total()}")

    # Discount rules
    no_discount = NoDiscount()
    threshold_discount = ThresholdDiscount(Money(30000), 10)  # 10% discount if total >= 300.00 UAH

    # Print amount due with and without discount
    print(f"Amount due with discount: {order.amount_due(threshold_discount)}")
    print(f"Amount due without discount: {order.amount_due(no_discount)}")

    # Try to add item after placing (should raise error)
    try:
        order.add(Item("New Item", Money(10000), 1))
    except ValueError as e:
        print(f"Error: {e}")

    # Test payment descriptions and refund
    card = Card("****4242")
    cash = Cash()
    loyalty = LoyaltyPoints(500)

    print(f"Description of card: {describe(card)}")
    print(f"Can refund card: {can_refund(card)}")

    print(f"Description of cash: {describe(cash)}")
    print(f"Can refund cash: {can_refund(cash)}")

    print(f"Description of loyalty points: {describe(loyalty)}")
    print(f"Can refund loyalty points: {can_refund(loyalty)}")

    # Check equality of Money
    print(f"Money(100) == Money(100): {Money(100) == Money(100)}")


if __name__ == "__main__":
    main()

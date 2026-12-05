from typing import List, Union, Optional
from enum import Enum

class OrderStatus(Enum):
    DRAFT = "DRAFT"
    PLACED = "PLACED"
    PAID = "PAID"

class Money:
    def __init__(self, kopiykas: int, currency: str = "UAH"):
        self.kopiykas = kopiykas
        self.currency = currency

    def __eq__(self, other: "Money") -> bool:
        if not isinstance(other, Money):
            return False
        return self.kopiykas == other.kopiykas and self.currency == other.currency

    def __repr__(self):
        return f"Money({self.kopiykas} {self.currency})"

    def plus(self, other: "Money") -> "Money":
        if self.currency != other.currency:
            raise ValueError("Cannot add different currencies.")
        return Money(self.kopiykas + other.kopiykas, self.currency)

    def minus(self, other: "Money") -> "Money":
        if self.currency != other.currency:
            raise ValueError("Cannot subtract different currencies.")
        return Money(self.kopiykas - other.kopiykas, self.currency)

    def multiply(self, n: int) -> "Money":
        return Money(self.kopiykas * n, self.currency)

    def share(self, percent: int) -> "Money":
        return Money(self.kopiykas * percent // 100, self.currency)

class Item:
    def __init__(self, name: str, price: Money, qty: int):
        self.name = name
        self.price = price
        self.qty = qty

class Order:
    def __init__(self, number: str):
        self.number = number
        self.status = OrderStatus.DRAFT
        self.items: List[Item] = []

    def add(self, it: Item):
        if self.status != OrderStatus.DRAFT:
            raise ValueError("Cannot add item to order after it is placed.")
        self.items.append(it)

    def place(self):
        self.status = OrderStatus.PLACED

    def total(self) -> Money:
        total = Money(0)
        for item in self.items:
            total = total.plus(item.price.multiply(item.qty))
        return total

    def amount_due(self, r: "DiscountRule") -> Money:
        total = self.total()
        discount = r.discount(total)
        return total.minus(discount)

class DiscountRule:
    def discount(self, total: Money) -> Money:
        raise NotImplementedError("DiscountRule is abstract")

class ThresholdDiscount(DiscountRule):
    def __init__(self, threshold: Money, percent: int):
        self.threshold = threshold
        self.percent = percent

    def discount(self, total: Money) -> Money:
        if total.kopiykas >= self.threshold.kopiykas:
            return total.share(self.percent)
        return Money(0)

class NoDiscount(DiscountRule):
    def discount(self, total: Money) -> Money:
        return Money(0)

class Payment:
    def describe(self) -> str:
        raise NotImplementedError("Payment is abstract")

    def can_refund(self) -> bool:
        raise NotImplementedError("Payment is abstract")

class Card(Payment):
    def __init__(self, mask: str):
        self.mask = mask

    def describe(self) -> str:
        return f"Card ending with {self.mask}"

    def can_refund(self) -> bool:
        return True

class Cash(Payment):
    def describe(self) -> str:
        return "Cash"

    def can_refund(self) -> bool:
        return False

class LoyaltyPoints(Payment):
    def __init__(self, qty: int):
        self.qty = qty

    def describe(self) -> str:
        return f"{self.qty} loyalty points"

    def can_refund(self) -> bool:
        return True

def describe(payment: Payment) -> str:
    return payment.describe()

def can_refund(payment: Payment) -> bool:
    return payment.can_refund()

def main():
    # Create money instances
    money_150 = Money(15000)  # 150.00
    money_85 = Money(8500)    # 85.00
    money_300 = Money(30000)  # 300.00

    # Create items
    item1 = Item("Borshch", money_150, 2)
    item2 = Item("Pampushky", money_85, 1)

    # Create order
    order = Order("1024")
    order.add(item1)
    order.add(item2)
    order.place()

    # Print total
    print(f"Total: {order.total()}")

    # Amount due with 10% discount from 300.00
    discount_rule = ThresholdDiscount(money_300, 10)
    amount_due_discount = order.amount_due(discount_rule)
    print(f"Amount due with 10% discount from 300.00: {amount_due_discount}")

    # Amount due without discount
    amount_due_no_discount = order.amount_due(NoDiscount())
    print(f"Amount due without discount: {amount_due_no_discount}")

    # Try to add item after placing (should fail)
    try:
        order.add(Item("Water", Money(1000), 1))  # 1.00
    except ValueError as e:
        print(f"Error: {e}")

    # Describe and check refund for different payments
    card_payment = Card("****4242")
    cash_payment = Cash()
    points_payment = LoyaltyPoints(500)

    print(f"Card description: {describe(card_payment)}, Can refund: {can_refund(card_payment)}")
    print(f"Cash description: {describe(cash_payment)}, Can refund: {can_refund(cash_payment)}")
    print(f"Loyalty points description: {describe(points_payment)}, Can refund: {can_refund(points_payment)}")

    # Check equality of money
    print(f"Money(100) == Money(100): {Money(100) == Money(100)}")

if __name__ == "__main__":
    main()

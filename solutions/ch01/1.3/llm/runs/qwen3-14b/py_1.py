class OrderStatus:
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
            raise ValueError("Cannot add Money of different currencies")
        return Money(self.kopiykas + other.kopiykas, self.currency)

    def minus(self, other: "Money") -> "Money":
        if self.currency != other.currency:
            raise ValueError("Cannot subtract Money of different currencies")
        if self.kopiykas < other.kopiykas:
            raise ValueError("Cannot subtract larger amount from smaller")
        return Money(self.kopiykas - other.kopiykas, self.currency)

    def multiply(self, n: int) -> "Money":
        return Money(self.kopiykas * n, self.currency)

    def share(self, percent: int) -> "Money":
        return Money(self.kopiykas * percent // 100, self.currency)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Money):
            return False
        return self.currency == other.currency and self.kopiykas == other.kopiykas

    def __str__(self):
        return f"{self.kopiykas / 100:.2f} {self.currency}"

    def __repr__(self):
        return f"Money({self.kopiykas}, '{self.currency}')"


class Item:
    def __init__(self, name: str, price: Money, qty: int):
        self.name = name
        self.price = price
        self.qty = qty

    def __str__(self):
        return f"{self.name} ({self.qty} x {self.price})"


class DiscountRule:
    def discount(self, total: Money) -> Money:
        raise NotImplementedError("DiscountRule must be implemented")


class ThresholdDiscount(DiscountRule):
    def __init__(self, threshold: Money, percent: int):
        self.threshold = threshold
        self.percent = percent

    def discount(self, total: Money) -> Money:
        if total >= self.threshold:
            return total.share(self.percent)
        return Money(0, total.currency)


class NoDiscount(DiscountRule):
    def discount(self, total: Money) -> Money:
        return Money(0, total.currency)


class Payment:
    def describe(self):
        raise NotImplementedError("describe must be implemented")

    def can_refund(self):
        raise NotImplementedError("can_refund must be implemented")


class Card(Payment):
    def __init__(self, mask: str):
        self.mask = mask

    def describe(self):
        return f"Card: ****{self.mask}"

    def can_refund(self):
        return True


class Cash(Payment):
    def describe(self):
        return "Cash"

    def can_refund(self):
        return False


class LoyaltyPoints(Payment):
    def __init__(self, qty: int):
        self.qty = qty

    def describe(self):
        return f"LoyaltyPoints: {self.qty} points"

    def can_refund(self):
        return True


def describe(payment: Payment):
    return payment.describe()


def can_refund(payment: Payment):
    return payment.can_refund()


class Order:
    def __init__(self, number: str):
        self.number = number
        self.status = OrderStatus.DRAFT
        self.items = []

    def add(self, item: Item):
        if self.status != OrderStatus.DRAFT:
            raise ValueError("Cannot add items to an order that is not in DRAFT status")
        self.items.append(item)

    def place(self):
        self.status = OrderStatus.PLACED

    def total(self) -> Money:
        total = Money(0)
        for item in self.items:
            total = total.plus(item.price.multiply(item.qty))
        return total

    def amount_due(self, discount_rule: DiscountRule) -> Money:
        total = self.total()
        discount = discount_rule.discount(total)
        return total.minus(discount)


def main():
    # Create items
    borshch_price = Money(15000)  # 150.00 UAH
    pampushky_price = Money(8500)  # 85.00 UAH

    borshch = Item("Borshch", borshch_price, 2)
    pampushky = Item("Pampushky", pampushky_price, 1)

    # Create order
    order = Order("1024")
    order.add(borshch)
    order.add(pampushky)

    # Place order
    order.place()

    # Calculate total
    print(f"Order {order.number} total: {order.total()}")

    # Create discount rules
    threshold_discount = ThresholdDiscount(Money(30000), 10)  # 10% discount from 300.00
    no_discount = NoDiscount()

    # Calculate amount due with and without discount
    print(f"Amount due with 10% discount from 300.00: {order.amount_due(threshold_discount)}")
    print(f"Amount due without discount: {order.amount_due(no_discount)}")

    # Try to add item after placing order (should raise error)
    try:
        order.add(Item("Vinegar", Money(1000), 1))
    except ValueError as e:
        print(f"Error: {e}")

    # Describe and check refund for different payments
    card_payment = Card("4242")
    cash_payment = Cash()
    loyalty_points = LoyaltyPoints(500)

    print(f"Description of card payment: {describe(card_payment)}")
    print(f"Can refund card: {can_refund(card_payment)}")
    print(f"Description of cash payment: {describe(cash_payment)}")
    print(f"Can refund cash: {can_refund(cash_payment)}")
    print(f"Description of loyalty points: {describe(loyalty_points)}")
    print(f"Can refund loyalty points: {can_refund(loyalty_points)}")

    # Check equality of Money
    money1 = Money(10000)
    money2 = Money(10000)
    print(f"Money(100) == Money(100): {money1 == money2}")


if __name__ == "__main__":
    main()

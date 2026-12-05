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
            raise ValueError("Cannot add Money with different currencies")
        return Money(self.kopiykas + other.kopiykas, self.currency)

    def minus(self, other: "Money") -> "Money":
        if self.currency != other.currency:
            raise ValueError("Cannot subtract Money with different currencies")
        if self.kopiykas < other.kopiykas:
            raise ValueError("Cannot subtract larger amount from smaller")
        return Money(self.kopiykas - other.kopiykas, self.currency)

    def multiply(self, n: int) -> "Money":
        return Money(self.kopiykas * n, self.currency)

    def share(self, percent: int) -> "Money":
        if percent < 0 or percent > 100:
            raise ValueError("Percent must be between 0 and 100")
        return Money(self.kopiykas * percent // 100, self.currency)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Money):
            return False
        return self.kopiykas == other.kopiykas and self.currency == other.currency

    def __repr__(self):
        return f"Money({self.kopiykas} {self.currency})"


class Item:
    def __init__(self, name: str, price: Money, qty: int):
        self.name = name
        self.price = price
        self.qty = qty

    def __repr__(self):
        return f"Item(name={self.name}, price={self.price}, qty={self.qty})"


class DiscountRule:
    def discount(self, total: Money) -> Money:
        raise NotImplementedError("Subclasses must implement discount method")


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
        raise NotImplementedError("Subclasses must implement describe method")

    def can_refund(self):
        raise NotImplementedError("Subclasses must implement can_refund method")


class Card(Payment):
    def __init__(self, mask: str):
        self.mask = mask

    def describe(self):
        return f"Card ending with {self.mask}"

    def can_refund(self):
        return True


class Cash(Payment):
    def describe(self):
        return "Cash payment"

    def can_refund(self):
        return False


class LoyaltyPoints(Payment):
    def __init__(self, qty: int):
        self.qty = qty

    def describe(self):
        return f"{self.qty} loyalty points"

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

    def add(self, it: Item):
        if self.status != OrderStatus.DRAFT:
            raise ValueError("Cannot add items to an order that is not in DRAFT status")
        self.items.append(it)

    def place(self):
        self.status = OrderStatus.PLACED

    def total(self) -> Money:
        total_amount = Money(0)
        for item in self.items:
            total_amount = total_amount.plus(item.price.multiply(item.qty))
        return total_amount

    def amount_due(self, r: DiscountRule) -> Money:
        total = self.total()
        discount = r.discount(total)
        return total.minus(discount)


def main():
    # Create items
    borshch_price = Money(15000)  # 150.00 UAH = 15000 kopiykas
    pampushky_price = Money(8500)  # 85.00 UAH = 8500 kopiykas

    borshch = Item("Borshch", borshch_price, 2)
    pampushky = Item("Pampushky", pampushky_price, 1)

    # Create order
    order = Order("1024")
    order.add(borshch)
    order.add(pampushky)

    # Place order
    order.place()

    # Print total
    print(f"Total for order {order.number}: {order.total()}")

    # Apply discount
    threshold_discount = ThresholdDiscount(Money(30000), 10)  # 10% discount from 300.00
    amount_due_with_discount = order.amount_due(threshold_discount)
    amount_due_without_discount = order.amount_due(NoDiscount())

    print(f"Amount due with 10% discount: {amount_due_with_discount}")
    print(f"Amount due without discount: {amount_due_without_discount}")

    # Try to add item after placing (should raise error)
    try:
        order.add(Item("Test", Money(100), 1))
    except ValueError as e:
        print(f"Error: {e}")

    # Describe and refund possibility
    card_payment = Card("**** 4242")
    cash_payment = Cash()
    loyalty_points_payment = LoyaltyPoints(500)

    print(f"Description of card payment: {describe(card_payment)}")
    print(f"Can refund card payment? {can_refund(card_payment)}")

    print(f"Description of cash payment: {describe(cash_payment)}")
    print(f"Can refund cash payment? {can_refund(cash_payment)}")

    print(f"Description of loyalty points payment: {describe(loyalty_points_payment)}")
    print(f"Can refund loyalty points payment? {can_refund(loyalty_points_payment)}")

    # Check equality of Money objects
    print(f"Money(100) == Money(100)? {Money(100) == Money(100)}")


if __name__ == "__main__":
    main()

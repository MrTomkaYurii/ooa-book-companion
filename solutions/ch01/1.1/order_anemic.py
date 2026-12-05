"""Exercise 1.1-6. The anaemic version: concept classes hold only fields, all the logic is in CalculationService."""
from dataclasses import dataclass, field
from decimal import Decimal


@dataclass
class OrderItem:          # data only: price and quantity without behaviour
    name: str
    price: Decimal
    qty: int


@dataclass
class Order:                 # data only: the item list is open to any change
    number: str
    pickup: bool = False
    items: list = field(default_factory=list)


class CalculationService:           # all behaviour is here; the discount rule is hard-wired into a condition again
    def __init__(self, discount_threshold: Decimal, share: Decimal, delivery_fee: Decimal, free_threshold: Decimal):
        self.discount_threshold, self.share = discount_threshold, share
        self.delivery_fee, self.free_threshold = delivery_fee, free_threshold

    def add(self, order: Order, item: OrderItem) -> None:
        if item.qty <= 0:                       # the service guards the invariant, not the object:
            raise ValueError("Quantity must be positive")   # order.items.append(...) bypasses it
        order.items.append(item)

    def total(self, order: Order) -> Decimal:
        return sum((item.price * item.qty for item in order.items), Decimal("0"))

    def discount(self, total: Decimal) -> Decimal:
        return (total * self.share).quantize(Decimal("0.01")) if total >= self.discount_threshold else Decimal("0")

    def amount_due(self, order: Order) -> Decimal:
        after = self.total(order) - self.discount(self.total(order))
        return after if order.pickup or after >= self.free_threshold else after + self.delivery_fee


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    service = CalculationService(Decimal("500"), Decimal("0.10"), Decimal("49"), Decimal("500"))
    for number, items, pickup in [("1024", [("Borshch", "150", 2), ("Pampushky", "85", 1)], False),
                                       ("1025", [("Varenyky", "160", 3), ("Uzvar", "85", 2)], False),
                                       ("1026", [("Deruny", "120", 2)], True)]:
        order = Order(number, pickup)
        for name, price, qty in items:
            service.add(order, OrderItem(name, Decimal(price), qty))
        print(f"{number}: {service.amount_due(order)}")
    order = Order("bad")
    order.items.append(OrderItem("Borshch", Decimal("150"), -3))   # invariant broken by bypassing the service
    print(f"Invariant bypassed: an order with quantity −3 has total {service.total(order)}")

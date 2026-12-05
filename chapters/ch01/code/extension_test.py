"""Check of change A (Listing 1.6): the "15 % off the product of the day" rule in the object-oriented and functional versions."""
import sys
from decimal import Decimal as D

import order_functional as f
import order_oop as o

sys.stdout.reconfigure(encoding="utf-8")


class DailyProductDiscount(o.DiscountRule):
    def __init__(self, order, product_name, share):
        self._order, self._name, self._share = order, product_name, share

    def discount(self, total):
        subtotal = o.ZERO
        for it in self._order.items:
            if it.name == self._name:
                subtotal = subtotal + it.subtotal()
        return subtotal.multiply(self._share)


def daily_product_discount(order, product_name, share):
    return lambda s: (sum((it.price * it.qty for it in order.items if it.name == product_name),
                          D("0")) * share).quantize(D("0.01"))


order = o.Order("1027")
order.add(o.OrderItem("Borshch", o.Money(D("150")), 2))
order.add(o.OrderItem("Pampushky", o.Money(D("85")), 1))
r_oop = order.amount_due(DailyProductDiscount(order, "Borshch", D("0.15")), o.Money(D("49")), o.Money(D("500"))).total
order_f = f.Order((f.Item("Borshch", D("150"), 2), f.Item("Pampushky", D("85"), 1)))
r_fn = f.amount_due(order_f, daily_product_discount(order_f := order_f, "Borshch", D("0.15")), f.delivery(D("49"), D("500")))
print("Object-oriented:", r_oop, "| Functional:", r_fn)
assert r_oop == r_fn

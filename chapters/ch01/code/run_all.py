"""Running the three versions on the same data and checking that the results agree."""
import sys
from decimal import Decimal as D

import order_functional as f
import order_oop as o
import order_procedural as p

sys.stdout.reconfigure(encoding="utf-8")
DATA = [  # (number, items [(name, price, qty)], pickup)
    ("1024", [("Borshch", "150", 2), ("Pampushky", "85", 1)], False),
    ("1025", [("Varenyky", "160", 3), ("Uzvar", "85", 2)], False),
    ("1026", [("Deruny", "120", 2)], True),
]

print(f"{'Order':<11}{'procedural':>12}{'object':>12}{'functional':>12}")
for number, items, pickup in DATA:
    r1 = p.handle({"items": [{"price": D(price), "qty": k} for _, price, k in items],
                     "pickup": pickup})
    order = o.Order(number, pickup)
    for n, price, k in items:
        order.add(o.OrderItem(n, o.Money(D(price)), k))
    r2 = order.amount_due(o.ThresholdDiscount(o.Money(D("500")), D("0.10")), o.Money(D("49")), o.Money(D("500"))).total
    r3 = f.amount_due(f.Order(tuple(f.Item(n, D(price), k) for n, price, k in items), pickup),
                     f.threshold_discount(D("500"), D("0.10")), f.delivery(D("49"), D("500")))
    assert r1 == r2 == r3, (r1, r2, r3)
    print(f"{number:<11}{r1:>12}{r2:>12}{r3:>12}")
print("The results of the three versions agree.")

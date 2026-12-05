"""Section 3.2. Manual translation of the OCL invariants (delivery.ocl) into Python and a check that on the same
objects the results match those of the Eclipse OCL engine (ocl_output.txt, lines A2).

Run from the project root:  python chapters/ch03/code/ocl_to_python.py
"""
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")


@dataclass
class OrderItem:
    qty: int
    price: float


@dataclass
class Merchant:
    min_order: float


@dataclass
class Order:
    number: str
    merchant: Merchant
    items: list = field(default_factory=list)

    # derive: self.items->collect(i | i.price * i.qty)->sum()
    @property
    def total(self):
        return sum(i.price * i.qty for i in self.items)


INVARIANTS = {  # OCL → Python: forAll → all(), notEmpty() → len() > 0, collect + sum → sum(...)
    "I1": lambda o: len(o.items) > 0,                           # self.items->notEmpty()
    "I2": lambda o: all(i.qty > 0 for i in o.items),            # ->forAll(i | i.qty > 0)
    "I3": lambda o: all(i.price >= 0 for i in o.items),         # ->forAll(i | i.price >= 0)
    "B6": lambda o: o.total >= o.merchant.min_order,            # ->sum() >= self.merchant.minOrder
}

pizza = Merchant(200.0)
orders = [
    Order("O-1", pizza, [OrderItem(2, 150), OrderItem(1, 89)]),
    Order("O-2", pizza, []),
    Order("O-3", pizza, [OrderItem(0, 150), OrderItem(2, 100)]),
    Order("O-4", pizza, [OrderItem(1, 120)]),
]

python_rows = {}
print(f"   {'object':<6} {'/total':<8}" + "".join(f" {k:<9}" for k in INVARIANTS))
for o in orders:
    row = ["yes" if f(o) else "VIOLATED" for f in INVARIANTS.values()]
    python_rows[o.number] = (f"{o.total:.2f}", row)
    print(f"   {o.number:<6} {python_rows[o.number][0]:<8}" + "".join(f" {v:<9}" for v in row))

ocl_rows = {}
for line in Path(__file__).with_name("ocl_output.txt").read_text(encoding="utf-8").splitlines():
    m = re.match(r"^\s+(O-\d)\s+(\S+)\s+(.+)$", line)
    if m:
        ocl_rows[m.group(1)] = (m.group(2), m.group(3).split())
same = all(python_rows[k] == ocl_rows.get(k) for k in python_rows)
print(f"Matches the Eclipse OCL results: {'yes' if same else 'NO'} "
      f"({len(python_rows)} objects × {len(INVARIANTS)} invariants + /total)")

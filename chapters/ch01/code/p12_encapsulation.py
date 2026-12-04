"""Section 1.2. Encapsulation: an "anaemic" order versus an order that guards its invariants."""
import sys
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum

sys.stdout.reconfigure(encoding="utf-8")


class OrderStatus(Enum):
    DRAFT = "draft"
    PLACED = "placed"
    PAID = "paid"
    CANCELLED = "cancelled"


# ---------- Variant A: a data structure with public fields ----------
@dataclass
class OrderA:
    number: str
    items: list = field(default_factory=list)      # anyone can change the list
    status: OrderStatus = OrderStatus.DRAFT
    total: Decimal = Decimal("0")                      # a stored value, not a computed one


# ---------- Variant B: an object that guards its invariants ----------
class RuleViolation(Exception):
    pass


@dataclass(frozen=True)
class Item:
    name: str
    price: Decimal
    qty: int

    def __post_init__(self):
        if self.price < 0 or self.qty <= 0:
            raise RuleViolation(f"Invalid item: {self}")

    def subtotal(self) -> Decimal:
        return self.price * self.qty


class OrderB:
    """Invariants: (I1) the contents may change only in the DRAFT status;
    (I2) only a non-empty order can be placed; (I3) the total always equals
    the sum of item costs (derived, not stored)."""

    def __init__(self, number: str):
        self._number = number
        self._items: list[Item] = []
        self._status = OrderStatus.DRAFT

    @property
    def status(self) -> OrderStatus:
        return self._status

    @property
    def items(self) -> tuple[Item, ...]:      # outside — only an immutable copy
        return tuple(self._items)

    def total(self) -> Decimal:                          # I3
        return sum((it.subtotal() for it in self._items), Decimal("0"))

    def add(self, item: Item) -> None:
        if self._status is not OrderStatus.DRAFT:   # I1
            raise RuleViolation(f"Cannot change an order in the “{self._status.value}” status")
        self._items.append(item)

    def place(self) -> None:
        if not self._items:                                 # I2
            raise RuleViolation("Cannot place an empty order")
        self._status = OrderStatus.PLACED

    def mark_paid(self) -> None:
        if self._status is not OrderStatus.PLACED:
            raise RuleViolation("Only a placed order can be paid")
        self._status = OrderStatus.PAID


if __name__ == "__main__":
    print("Variant A (public fields):")
    a = OrderA("1024")
    a.items.append({"name": "Borshch", "price": Decimal("150"), "qty": 2})
    a.total = Decimal("300")
    a.status = OrderStatus.PAID
    a.items.append({"name": "Pampushky", "price": Decimal("85"), "qty": 1})  # after payment!
    print(f"  status={a.status.value}, items={len(a.items)}, stored total={a.total}"
          f" — actual cost 385, the invariant is silently broken")

    print("Variant B (encapsulation):")
    b = OrderB("1024")
    b.add(Item("Borshch", Decimal("150"), 2))
    b.place()
    b.mark_paid()
    for attempt, action in [("add an item after payment", lambda: b.add(Item("Pampushky", Decimal("85"), 1))),
                        ("change the list from outside", lambda: b.items.append(None)),
                        ("place an empty one", lambda: OrderB("1025").place()),
                        ("negative price", lambda: Item("Uzvar", Decimal("-5"), 1))]:
        try:
            action()
            print(f"  {attempt}: ALLOWED")
        except (RuleViolation, AttributeError) as e:
            print(f"  {attempt}: rejected ({type(e).__name__}: {e})")
    print(f"  status={b.status.value}, items={len(b.items)}, total={b.total()}")

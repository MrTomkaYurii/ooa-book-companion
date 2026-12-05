"""Exercise 1.2-1. OrderB (listing 1.7) with a cancel() operation and a new invariant.

Preconditions of cancel() by status:
  DRAFT     — allowed, no refund needed;
  PLACED    — allowed, no refund needed (nothing was paid yet);
  PAID      — allowed, but a refund requirement arises;
  CANCELLED — forbidden (cancelling again).
New invariant I4: a cancelled order does not change its contents (follows from I1) and, if it was paid,
has a refund requirement.
"""
import sys
from decimal import Decimal

sys.path.insert(0, "chapters/ch01/code")
from p12_encapsulation import Item, RuleViolation, OrderStatus, OrderB  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

OCL = """
context OrderB
inv I4: self.status = OrderStatus::CANCELLED and self.wasPaid
        implies self.refundNeeded

context OrderB::add(i : Item)
pre  I1: self.status = OrderStatus::DRAFT      -- the contents of a cancelled order do not change

context OrderB::place()
pre:  self.status = OrderStatus::DRAFT and self.items->notEmpty()   -- the status is missing in listing 1.7

context OrderB::cancel()
pre:  self.status <> OrderStatus::CANCELLED
post: self.status = OrderStatus::CANCELLED
post: self.items = self.items@pre                    -- cancelling does not change the contents
post: self.refundNeeded = (self.status@pre = OrderStatus::PAID)
"""


class CancellableOrder(OrderB):
    def __init__(self, number: str):
        super().__init__(number)
        self._was_paid = False
        self._refund_needed = False

    @property
    def refund_needed(self) -> bool:
        return self._refund_needed

    def place(self) -> None:
        # Finding: in listing 1.7 place() does not check the status, so a cancelled order can be placed again.
        if self._status is not OrderStatus.DRAFT:
            raise RuleViolation(f"Only a draft can be placed, not “{self._status.value}”")
        super().place()

    def mark_paid(self) -> None:
        super().mark_paid()
        self._was_paid = True

    def cancel(self) -> None:
        if self._status is OrderStatus.CANCELLED:
            raise RuleViolation("The order is already cancelled")
        self._refund_needed = self._status is OrderStatus.PAID
        self._status = OrderStatus.CANCELLED
        self._check_invariants()

    def _check_invariants(self) -> None:
        if self._status is OrderStatus.CANCELLED and self._was_paid:      # I4
            assert self._refund_needed, "I4: a paid cancelled order without a refund"


def scenario(title, actions):
    order = CancellableOrder("1024")
    result = []
    for text, action in actions:
        try:
            action(order)
            result.append(f"{text}: yes")
        except RuleViolation as e:
            result.append(f"{text}: rejected ({e})")
    print(f"{title}\n  " + "\n  ".join(result) +
          f"\n  → status={order.status.value}, items={len(order.items)}, total={order.total()}, refund={order.refund_needed}")


if __name__ == "__main__":
    print("Invariant and contracts (OCL):" + OCL)
    borshch = Item("Borshch", Decimal("150"), 2)
    add, place, pay, cancel = (lambda o: o.add(borshch)), (lambda o: o.place()), (lambda o: o.mark_paid()), (lambda o: o.cancel())
    scenario("S1. Cancelling a draft", [("add borshch", add), ("cancel", cancel)])
    scenario("S2. Cancelling a placed order", [("add borshch", add), ("place", place), ("cancel", cancel)])
    scenario("S3. Cancelling a paid order", [("add borshch", add), ("place", place), ("pay", pay), ("cancel", cancel)])
    scenario("S4. Changes after cancelling", [("add borshch", add), ("cancel", cancel), ("add more", add), ("place", place),
                                             ("cancel again", cancel)])


def listing_17_defect():
    """Reproduces the defect of the base class: a cancelled order is placed again."""
    order = OrderB("1025")
    order.add(Item("Borshch", Decimal("150"), 1))
    order._status = OrderStatus.CANCELLED          # the state after cancelling (listing 1.7 has no cancellation)
    order.place()
    return order.status.value


if __name__ == "__main__":
    print(f"Defect of listing 1.7: OrderB.place() from the status \"cancelled\" → \"{listing_17_defect()}\"")

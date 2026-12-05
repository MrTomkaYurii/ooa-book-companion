"""Exercise 1.4-3. Tests of the cancel_order contract (contract_uc5.txt): one test per item.

  python solutions/ch01/1.4/test_uc5.py
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from uc5 import (Money, Catalog, Customer, Compensation, CheckoutController, CancellationController,  # noqa: E402
                 CashPayment, CardPayment, Refund, PreconditionViolation, Merchant,
                 OrderRepository, CustomerRepository, MerchantRepository, OrderStatus, Product)


class UC5ContractTest(unittest.TestCase):
    def setUp(self):
        self.repo = OrderRepository()
        self.olha = Customer("c-7", "Olha", bonuses=10)
        self.petro = Customer("c-8", "Petro")
        checkout = CheckoutController(
            Catalog([Product("t-1", "Borshch", Money(15000), "p-1"), Product("t-2", "Pampushky", Money(8500), "p-1")]),
            self.repo, MerchantRepository([Merchant("p-1", "Varenychka", Money(20000))]))
        self.cancellation = CancellationController(self.repo, CustomerRepository([self.olha, self.petro]))
        self.o = checkout.place_order("c-7", "p-1", [("t-1", 2), ("t-2", 1)])     # 385,00

    def snapshot(self):
        o = self.o
        return (o.status, o.cancellation_reason, o.items, o.courier_id, o.reimbursement, self.olha.bonuses)

    # --- preconditions ---
    def test_R1_missing_order_rejected(self):
        with self.assertRaises(PreconditionViolation):
            self.cancellation.cancel_order("c-7", "9999", "changed my mind")

    def test_R2_foreign_order_rejected_unchanged(self):
        before = self.snapshot()
        with self.assertRaises(PreconditionViolation):
            self.cancellation.cancel_order("c-8", self.o.number, "changed my mind")
        self.assertEqual(self.snapshot(), before)

    def test_R3_repeated_cancel_rejected_unchanged(self):
        self.o.mark_paid(CashPayment(Money(38500)))
        self.cancellation.cancel_order("c-7", self.o.number, "changed my mind")
        before = self.snapshot()
        with self.assertRaises(PreconditionViolation):
            self.cancellation.cancel_order("c-7", self.o.number, "once more")
        self.assertEqual(self.snapshot(), before)                       # bonuses not credited twice

    def test_R4_empty_reason_rejected_unchanged(self):
        before = self.snapshot()
        with self.assertRaises(PreconditionViolation):
            self.cancellation.cancel_order("c-7", self.o.number, "   ")
        self.assertEqual(self.snapshot(), before)

    # --- postconditions ---
    def test_P1_status_and_reason(self):
        self.cancellation.cancel_order("c-7", self.o.number, "too long to wait")
        self.assertIs(self.o.status, OrderStatus.CANCELLED)
        self.assertEqual(self.o.cancellation_reason, "too long to wait")

    def test_P2_card_paid_refund_created(self):
        self.o.mark_paid(CardPayment(Money(38500), "**** 4242"))
        r = self.cancellation.cancel_order("c-7", self.o.number, "too long to wait")
        self.assertEqual(r, Refund(Money(38500), "**** 4242"))
        self.assertIs(self.o.reimbursement, r)
        self.assertEqual(self.olha.bonuses, 10)                    # no bonuses credited

    def test_P3_cash_paid_bonus_compensation(self):
        self.o.mark_paid(CashPayment(Money(38550)))
        r = self.cancellation.cancel_order("c-7", self.o.number, "cold borshch")
        self.assertEqual(r, Compensation(385, "c-7"))             # whole hryvnias
        self.assertEqual(self.olha.bonuses, 10 + 385)

    def test_P4_courier_link_broken(self):
        self.o.assign_courier("k-3")
        self.cancellation.cancel_order("c-7", self.o.number, "changed my mind")
        self.assertIsNone(self.o.courier_id)

    def test_P5_order_and_items_kept(self):
        items_before = self.o.items
        self.cancellation.cancel_order("c-7", self.o.number, "changed my mind")
        self.assertIs(self.repo.find(self.o.number), self.o)
        self.assertEqual(self.o.items, items_before)

    # --- invariant ---
    def test_Inv_unpaid_no_reimbursement(self):
        r = self.cancellation.cancel_order("c-7", self.o.number, "changed my mind")
        self.assertIsNone(r)
        self.assertEqual(self.olha.bonuses, 10)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    unittest.main(verbosity=2)

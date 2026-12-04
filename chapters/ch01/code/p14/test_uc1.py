"""Section 1.4. Checking the contract of operation place_order: postconditions and preconditions."""
import sys
import unittest

from uc1 import (Money, Catalog, CheckoutController, PreconditionViolation, OrderRepository,
                 OrderStatus, Product)


class UC1ContractTest(unittest.TestCase):
    def setUp(self):
        self.borshch = Product("t-1", "Borshch", Money(15000), "p-1")
        self.pampushky = Product("t-2", "Pampushky", Money(8500), "p-1")
        self.pizza = Product("t-9", "Pizza", Money(21000), "p-2")
        self.repo = OrderRepository()
        self.k = CheckoutController(Catalog([self.borshch, self.pampushky, self.pizza]), self.repo)

    # --- postconditions ---
    def test_P1_order_created_with_number_and_links(self):
        order = self.k.place_order("c-7", "p-1", [("t-1", 2), ("t-2", 1)])
        self.assertEqual((order.number, order.customer_id, order.merchant_id), ("1024", "c-7", "p-1"))

    def test_P2_item_created_for_each_line(self):
        order = self.k.place_order("c-7", "p-1", [("t-1", 2), ("t-2", 1)])
        self.assertEqual([(it.product_id, it.qty) for it in order.items], [("t-1", 2), ("t-2", 1)])

    def test_P3_item_keeps_historical_price(self):
        order = self.k.place_order("c-7", "p-1", [("t-1", 2)])
        self.borshch.price = Money(17000)                    # the merchant changed the price after the order
        self.assertEqual(order.items[0].price, Money(15000))
        self.assertEqual(order.total(), Money(30000))

    def test_P4_status_created_and_order_saved(self):
        order = self.k.place_order("c-7", "p-1", [("t-1", 1)])
        self.assertIs(order.status, OrderStatus.CREATED)
        self.assertIs(self.repo._records[order.number], order)

    def test_P5_total_equals_sum_of_subtotals(self):
        order = self.k.place_order("c-7", "p-1", [("t-1", 2), ("t-2", 1)])
        self.assertEqual(order.total(), Money(38500))

    # --- preconditions ---
    def test_R1_empty_cart_rejected(self):
        with self.assertRaises(PreconditionViolation):
            self.k.place_order("c-7", "p-1", [])

    def test_R2_other_merchant_product_rejected(self):
        with self.assertRaises(PreconditionViolation):
            self.k.place_order("c-7", "p-1", [("t-1", 1), ("t-9", 1)])

    def test_R3_nonpositive_qty_rejected(self):
        with self.assertRaises(PreconditionViolation):
            self.k.place_order("c-7", "p-1", [("t-1", 0)])

    def test_R4_unknown_product_rejected(self):
        with self.assertRaises(PreconditionViolation):
            self.k.place_order("c-7", "p-1", [("t-404", 1)])

    def test_R5_failed_operation_saves_nothing(self):
        with self.assertRaises(PreconditionViolation):
            self.k.place_order("c-7", "p-1", [("t-1", 1), ("t-9", 1)])
        self.assertEqual(self.repo._records, {})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    unittest.main(verbosity=2)

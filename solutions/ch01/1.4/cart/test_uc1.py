"""Section 1.4. Check of the contract of place_order: postconditions and preconditions.
Exercise 1.4-4: version 3 — the cart persists between sessions (contract contract_uc1.txt)."""
import sys
import tempfile
import unittest
from pathlib import Path

from uc1 import (Money, Catalog, CartController, CheckoutController, PreconditionViolation, Merchant,
                 OrderRepository, CartRepository, MerchantRepository, OrderStatus, Product)


class UC1ContractTest(unittest.TestCase):
    def setUp(self):
        self.borshch = Product("t-1", "Borshch", Money(15000), "p-1")
        self.pampushky = Product("t-2", "Pampushky", Money(8500), "p-1")
        self.pizza = Product("t-9", "Pizza", Money(21000), "p-2")
        self.repo = OrderRepository()
        merchants = MerchantRepository([Merchant("p-1", "Varenychka", Money(20000)),
                                         Merchant("p-2", "Pizzeria", Money(0))])
        self.file = Path(tempfile.mkdtemp()) / "carts.json"
        self.catalog = Catalog([self.borshch, self.pampushky, self.pizza])
        self.cart = CartController(self.catalog, CartRepository(self.file))
        self.checkout = CheckoutController(self.catalog, self.repo, merchants, CartRepository(self.file))

    def put(self, *lines):
        for product_id, qty in lines:
            self.cart.add_to_cart("c-7", product_id, qty)

    # --- the cart: add_to_cart ---
    def test_CP1_cart_created_for_the_product_merchant(self):
        c = self.cart.add_to_cart("c-7", "t-1", 1)
        self.assertEqual((c.customer_id, c.merchant_id), ("c-7", "p-1"))

    def test_CP2_adding_again_increases_qty(self):
        self.put(("t-1", 1), ("t-1", 2))
        self.assertEqual([(it.product_id, it.qty) for it in CartRepository(self.file).find("c-7").items],
                         [("t-1", 3)])

    def test_cart_total_at_current_prices(self):
        c = self.cart.add_to_cart("c-7", "t-1", 2)
        self.borshch.price = Money(16000)
        self.assertEqual(c.total(self.catalog), Money(32000))

    def test_C1_unknown_product_rejected(self):
        with self.assertRaises(PreconditionViolation):
            self.cart.add_to_cart("c-7", "t-404", 1)

    def test_C2_nonpositive_qty_rejected(self):
        with self.assertRaises(PreconditionViolation):
            self.cart.add_to_cart("c-7", "t-1", 0)

    def test_C3_other_merchant_rejected_cart_unchanged(self):
        self.put(("t-1", 1))
        with self.assertRaises(PreconditionViolation):
            self.cart.add_to_cart("c-7", "t-9", 1)
        self.assertEqual(len(CartRepository(self.file).find("c-7").items), 1)

    def test_cart_persists_between_sessions(self):
        self.put(("t-1", 2))
        new_session = CheckoutController(self.catalog, self.repo, self.checkout._merchants, CartRepository(self.file))
        o = new_session.place_order("c-7")
        self.assertEqual(o.total(), Money(30000))

    # --- postconditions ---
    def test_P1_order_created_with_number_and_links(self):
        self.put(("t-1", 2), ("t-2", 1))
        o = self.checkout.place_order("c-7")
        self.assertEqual((o.number, o.customer_id, o.merchant_id), ("1024", "c-7", "p-1"))

    def test_P2_item_created_for_each_line(self):
        self.put(("t-1", 2), ("t-2", 1))
        o = self.checkout.place_order("c-7")
        self.assertEqual([(it.product_id, it.qty) for it in o.items], [("t-1", 2), ("t-2", 1)])

    def test_P3_item_keeps_historical_price(self):
        self.put(("t-1", 2))
        o = self.checkout.place_order("c-7")                                       # 300.00 ≥ 200.00
        self.borshch.price = Money(17000)                    # the merchant changed the price after the order
        self.assertEqual(o.items[0].price, Money(15000))
        self.assertEqual(o.total(), Money(30000))

    def test_P3_price_taken_at_placing_not_at_adding(self):
        self.put(("t-1", 2))
        self.borshch.price = Money(16000)                    # the price changed while the product was in the cart
        self.assertEqual(self.checkout.place_order("c-7").items[0].price, Money(16000))

    def test_P4_status_created_and_order_saved(self):
        self.put(("t-1", 2))
        o = self.checkout.place_order("c-7")
        self.assertIs(o.status, OrderStatus.CREATED)
        self.assertIs(self.repo._records[o.number], o)

    def test_P5_total_equals_sum_of_subtotals(self):
        self.put(("t-1", 2), ("t-2", 1))
        o = self.checkout.place_order("c-7")
        self.assertEqual(o.total(), Money(38500))

    def test_P6_cart_deleted_after_placing(self):
        self.put(("t-1", 2))
        self.checkout.place_order("c-7")
        self.assertIsNone(CartRepository(self.file).find("c-7"))

    # --- preconditions ---
    def test_R1_empty_cart_rejected(self):
        with self.assertRaises(PreconditionViolation):
            self.checkout.place_order("c-7")

    def test_R5_total_below_minimum_rejected(self):                       # new precondition
        self.put(("t-2", 1))                                                # 85.00 < 200.00
        with self.assertRaises(PreconditionViolation):
            self.checkout.place_order("c-7")
        self.assertEqual(self.repo._records, {})

    def test_R5_boundary_exact_minimum_accepted(self):
        self.checkout._merchants._merchants["p-1"].min_order = Money(15000)
        self.put(("t-1", 1))                                                # 150.00 = 150.00
        o = self.checkout.place_order("c-7")
        self.assertIs(o.status, OrderStatus.CREATED)

    def test_R6_failed_operation_saves_nothing_and_cart_stays(self):
        self.put(("t-2", 1))
        with self.assertRaises(PreconditionViolation):
            self.checkout.place_order("c-7")
        self.assertEqual(self.repo._records, {})
        self.assertIsNotNone(CartRepository(self.file).find("c-7"))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    unittest.main(verbosity=2)

"""Acceptance criteria of US-03, US-05, US-08 as tests. The IMPL environment variable selects the implementation (order_v4 | order_v4_full)."""
import importlib
import os
import unittest

impl = importlib.import_module(os.environ.get("IMPL", "order_v4"))
S = importlib.import_module("order_v4").S


def order(*events):
    o = impl.Order("O-1")
    for e in events:
        o.handle(e)
    if hasattr(o, "actions"):
        o.actions.clear()   # "Given": actions of the history do not count
    return o


class US03_PaymentOfOrder(unittest.TestCase):
    def test_state_paid(self):
        o = order()
        o.handle("paymentConfirmed")
        self.assertEqual(o.status, S.PAID)

    def test_merchant_notified(self):
        o = order()
        o.handle("paymentConfirmed")
        self.assertIn("notifyMerchant", getattr(o, "actions", []))


class US05_CancellationOfPaidOrder(unittest.TestCase):
    def test_state_cancelled(self):
        o = order("paymentConfirmed")
        o.handle("cancel")
        self.assertEqual(o.status, S.CANCELLED)

    def test_money_refunded(self):
        o = order("paymentConfirmed")
        o.handle("cancel")
        self.assertIn("refundMoney", getattr(o, "actions", []))


class US08_HandoverToWaitingCourier(unittest.TestCase):
    def test_state_handedToCourier(self):
        o = order("paymentConfirmed", "merchantAccepted")
        o.handle("courierPickedUp")
        o.handle("merchantMarkedReady")
        self.assertEqual(o.status, S.HANDED_TO_COURIER)

    def test_customer_notified(self):
        o = order("paymentConfirmed", "merchantAccepted")
        o.handle("courierPickedUp")
        o.handle("merchantMarkedReady")
        self.assertIn("notifyCustomer", getattr(o, "actions", []))


if __name__ == "__main__":
    unittest.main(verbosity=2)

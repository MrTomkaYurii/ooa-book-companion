"""Order life cycle tests: check that the code behaves like the state machine order_states.puml."""
import unittest

from order import InvalidTransition, Order, OrderStatus as S


class OrderLifecycleTest(unittest.TestCase):
    def walk(self, *events):
        order = Order("O-1")
        for event in events:
            order.handle(event)
        return order.status

    def test_successful_delivery(self):
        self.assertEqual(self.walk("paymentConfirmed", "merchantAccepted", "courierPickedUp",
                                     "confirmDelivery"), S.DELIVERED)

    def test_cancel_before_payment(self):
        self.assertEqual(self.walk("cancel"), S.CANCELLED)

    def test_payment_timeout(self):
        self.assertEqual(self.walk("after(15 min)"), S.CANCELLED)

    def test_cancel_while_preparing(self):
        self.assertEqual(self.walk("paymentConfirmed", "merchantAccepted", "cancel"), S.CANCELLED)

    def test_cannot_cancel_after_courier_pickup(self):
        with self.assertRaises(InvalidTransition):
            self.walk("paymentConfirmed", "merchantAccepted", "courierPickedUp", "cancel")

    def test_delivered_is_final(self):
        with self.assertRaises(InvalidTransition):
            self.walk("paymentConfirmed", "merchantAccepted", "courierPickedUp", "confirmDelivery",
                        "cancel")


if __name__ == "__main__":
    unittest.main()

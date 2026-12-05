"""Exercise 2.3-1. Tests of the Delivery state machine and its consistency with the Order state machine."""
import unittest

from delivery import InvalidTransition, Delivery, DeliveryStatus as D
from order import Order, OrderStatus as S


class DeliveryTest(unittest.TestCase):
    def run_events(self, *events):
        d = Delivery("O-1")
        for e in events:
            d.handle(e)
        return d

    def test_successful_delivery(self):
        self.assertIs(self.run_events("courierAssigned", "courierPickedUp", "handOver").status, D.HANDED_OVER)

    def test_courier_decline_returns_to_waiting(self):
        self.assertIs(self.run_events("courierAssigned", "courierDeclined").status, D.AWAITING_COURIER)

    def test_escalation_without_courier(self):
        self.assertIs(self.run_events("after(10 min)", "courierAssignedManually").status, D.COURIER_ASSIGNED)

    def test_one_retry_succeeds(self):
        d = self.run_events("courierAssigned", "courierPickedUp", "customerUnavailable", "retry", "handOver")
        self.assertIs(d.status, D.HANDED_OVER)

    def test_attempt_limit_returns_to_merchant(self):
        d = self.run_events("courierAssigned", "courierPickedUp", "customerUnavailable", "retry",
                            "customerUnavailable", "retry")
        self.assertIs(d.status, D.RETURNED_TO_MERCHANT)
        self.assertEqual(d.attempts, 2)

    def test_cannot_cancel_on_the_way(self):
        with self.assertRaises(InvalidTransition):
            self.run_events("courierAssigned", "courierPickedUp", "orderCancelled")

    def test_consistency_with_order(self):
        """Events sent by Delivery bring the Order to "delivered" without invalid transitions."""
        o = Order("O-1")
        o.handle("paymentConfirmed")
        o.handle("merchantAccepted")
        d = self.run_events("courierAssigned", "courierPickedUp", "handOver")
        for event in d.outgoing_events:
            o.handle(event)
        self.assertIs(o.status, S.DELIVERED)


if __name__ == "__main__":
    unittest.main(verbosity=2)

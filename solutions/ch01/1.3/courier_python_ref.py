"""Exercise 1.3-4. The Python reference for comparison with courier.kt.

The Courier class of p12_couriers_composition.py does not realise the transport interface: for a courier to "be" a
transport (to have vehicle_name, max_weight, fare()), Python needs forwarding methods — three of them, written by hand.
"""
import sys
from decimal import Decimal as D

sys.path.insert(0, "chapters/ch01/code")
import p12_couriers_composition as c  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")


class TransportCourier(c.Courier):
    @property
    def vehicle_name(self):                       # forwarder 1
        return self.vehicle.name

    @property
    def max_weight(self):            # forwarder 2
        return self.vehicle.max_weight

    def fare(self, distance):             # forwarder 3
        return self.vehicle.fare(distance)


a = TransportCourier("Olia", c.BICYCLE, c.Freelance())
print(f"python:  {a.name}, {a.vehicle_name}, 3 km → {a.payout(D('3'))}; 12 kg: {a.can_carry(D('12'))}")
a.switch_vehicle(c.CAR)
print(f"python:  after switchVehicle(CAR): {a.vehicle_name}, 3 km → {a.payout(D('3'))}; 12 kg: {a.can_carry(D('12'))}")
p = TransportCourier("Petro", c.FOOT, c.FullTime())
print(f"full-time: {p.name}, {p.vehicle_name}, 3 km → {p.payout(D('3'))}")

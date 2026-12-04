"""Section 1.2. Comparing the two courier designs: same results, different cost of change."""
import sys
from decimal import Decimal as D

import p12_couriers_composition as k
import p12_couriers_inheritance as u

sys.stdout.reconfigure(encoding="utf-8")

CASES = [  # (vehicle, full_time?, distance, weight)
    ("foot", True, D("2.5"), D("3")),
    ("foot", False, D("2.5"), D("3")),
    ("bicycle", True, D("4"), D("8")),
    ("bicycle", False, D("4"), D("8")),
    ("car", True, D("12"), D("25")),
    ("car", False, D("12"), D("25")),
]
CLASSES_IN = {("foot", True): u.FullTimeFootCourier, ("foot", False): u.FreelanceFootCourier,
           ("bicycle", True): u.FullTimeBikeCourier, ("bicycle", False): u.FreelanceBikeCourier,
           ("car", True): u.FullTimeCarCourier, ("car", False): u.FreelanceCarCourier}
VEHICLE_K = {"foot": k.FOOT, "bicycle": k.BICYCLE, "car": k.CAR}

print(f"{'Vehicle':<12}{'Terms':<13}{'km':>5}{'inheritance':>14}{'composition':>12}")
for t, staff, km, weight in CASES:
    a = CLASSES_IN[(t, staff)]("Olena")
    b = k.Courier("Olena", VEHICLE_K[t], k.FullTime() if staff else k.Freelance())
    assert a.payout(km) == b.payout(km) and a.can_carry(weight) == b.can_carry(weight)
    print(f"{t:<12}{'full-time' if staff else 'freelance':<13}{km:>5}{a.payout(km):>14}{b.payout(km):>12}")

# A change of real-world state: courier Olena has switched from a bicycle to a car
b = k.Courier("Olena", k.BICYCLE, k.Freelance())
saved_id = id(b)
b.switch_vehicle(k.CAR)
print(f"\nComposition: the same person (id preserved: {id(b) == saved_id}), can carry 25 kg: {b.can_carry(D('25'))}")
a = u.FreelanceBikeCourier("Olena")
print(f"Inheritance: the class of an object cannot change; a new object is needed "
      f"{u.FreelanceCarCourier.__name__}, the delivery history has to be moved by hand")

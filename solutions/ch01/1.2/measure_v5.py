"""Exercise 1.2-3. Metrics and size of change of the two courier designs before and after B5; a check of equal results."""
import ast
import difflib
import subprocess
import sys
from decimal import Decimal as D

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, "solutions/ch01/1.2")
PAIRS = [("chapters/ch01/code/p12_couriers_inheritance.py", "solutions/ch01/1.2/couriers_inheritance_v5.py"),
        ("chapters/ch01/code/p12_couriers_composition.py", "solutions/ch01/1.2/couriers_composition_v5.py")]


def classes(p):
    return {n.name for n in ast.parse(open(p, encoding="utf-8").read()).body if isinstance(n, ast.ClassDef)}


for old, new in PAIRS:
    a = open(old, encoding="utf-8").read().splitlines()
    b = open(new, encoding="utf-8").read().splitlines()
    is_code = lambda l: l.strip() and not l.strip().startswith("#")
    added = sum(1 for l in difflib.ndiff(a, b) if l.startswith("+ ") and is_code(l[2:]))
    removed = sum(1 for l in difflib.ndiff(a, b) if l.startswith("- ") and is_code(l[2:]))
    fresh = sorted(classes(new) - classes(old))
    print(f"{new.split('/')[-1]}: new classes {len(fresh)} {fresh}; code lines added {added}, changed/removed {removed}")
    for p in (old, new):
        r = subprocess.run([sys.executable, "tools/oo_metrics.py", p], capture_output=True, text=True, encoding="utf-8")
        print("   ", r.stdout.strip().splitlines()[-1])

import couriers_composition_v5 as B
import couriers_inheritance_v5 as A
print("Check of equal results (distances 3 km and 0.5 km):")
for label, c_a, vehicle, terms in [
    ("scooter, full-time", A.FullTimeScooterCourier("Ira"), B.SCOOTER, B.FullTime()),
    ("scooter, partner", A.PartnerScooterCourier("Ira"), B.SCOOTER, B.Partner()),
    ("foot, partner (minimum 40)", A.PartnerFootCourier("Ira"), B.FOOT, B.Partner()),
    ("car, freelance", A.FreelanceCarCourier("Ira"), B.CAR, B.Freelance())]:
    c_b = B.Courier("Ira", vehicle, terms)
    for distance in (D("0.5"), D("3")):
        assert c_a.payout(distance) == c_b.payout(distance)
    print(f"  {label}: 3 km — {c_a.payout(D('3'))} = {c_b.payout(D('3'))}; 0.5 km — {c_a.payout(D('0.5'))} = "
          f"{c_b.payout(D('0.5'))}; can carry 9 kg: {c_a.can_carry(D('9'))}")

"""Exercise 4.1-6. Postconditions and invariant of the merchant compensation (SR-07) on a model with a Compensation class."""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "ch03/3.2"))
sys.stdout.reconfigure(encoding="utf-8")
from oclkit import ocl, order  # noqa: E402

MODEL, CFG = HERE / "domain_compensation.puml", HERE / "roles_compensation.json"
print("1. Document compensation.ocl:", ocl([("DOC", HERE / "compensation.ocl")], MODEL, CFG)[0].replace("\t", " "))
INV = ("self.compensation->notEmpty() implies (self.compensation.amount = self.total "
       "and self.compensation.merchant = self.merchant)")
POST = "self.compensation->notEmpty()"


def compensation(order_name, amount, seller):
    return [("OBJ", order_name + "-c", "Compensation"), ("SET", order_name + "-c", "amount", amount),
            ("SET", order_name + "-c", "merchant", seller), ("SET", order_name, "compensation", order_name + "-c")]


rows = [("INV", "inv", "Order", INV), ("INV", "post", "Order", POST)]
cases = {"a": ("correct: the order total", 389, None), "b": ("only one item's amount", 300, None),
         "c": ("compensation not recorded", None, None), "d": ("to another merchant", 389, "other")}
for name, (_label, amount, who) in cases.items():
    rows += order(name, [(2, 150, "pizza"), (1, 89, "juice")])
    if who:
        rows += [("OBJ", name + "-other", "Merchant")]
    if amount is not None:
        rows += compensation(name, amount, name + ("-other" if who else "-pizza"))
    rows += [("CHECK", "inv", name), ("CHECK", "post", name)]
out = [x.split("\t") for x in ocl(rows, MODEL, CFG)]
print("2. Check on objects (an order for 389)")
for name, (label, _a, _w) in cases.items():
    value = {k: next(x[3] for x in out if x[:3] == ["CHECK", k, name]) for k in ("inv", "post")}
    print(f"   {label:<28} invariant: {value['inv']:<7} postcondition «recorded»: {value['post']}")

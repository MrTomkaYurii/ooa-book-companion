"""Exercises 5.2-1, 5.2-2, 5.2-3. Invariants of payments, reviews and promo codes, and the pickup object diagram.

  python solutions/ch05/5.2/check_invariants.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "ch03/3.2"))
sys.stdout.reconfigure(encoding="utf-8")
from oclkit import ocl  # noqa: E402

MODEL, CFG = HERE / "domain_reviews.puml", HERE / "roles.json"
OK = "p.result = PaymentResult::successful"
PAID = f"self.payments->select(p | p.kind = PaymentKind::payment and {OK})"
BACK = f"self.payments->select(p | p.kind = PaymentKind::refund and {OK})"
INV = {  # code: (context, name, expression)
    "PM1": ("Order", "payments do not exceed the total", f"{PAID}->collect(p | p.amount)->sum() <= self.total"),
    "PM2": ("Order", "refunds do not exceed payments",
            f"{BACK}->collect(p | p.amount)->sum() <= {PAID}->collect(p | p.amount)->sum()"),
    "PM3": ("Order", "paid has a successful payment",
            f"self.status = OrderStatus::paid implies {PAID}->notEmpty()"),
    "PM4": ("Order", "refund by the same method",
            f"{BACK}->forAll(r | {PAID}->exists(q | q.method = r.method))"),
    "TC": ("Order", "total includes the discount",
           "self.total = self.items->collect(p | p.qty * p.price)->sum() - "
           "self.applications->collect(a | a.discountAmount)->sum()"),
    "RV1": ("Review", "only for a delivered order", "self.order.status = OrderStatus::delivered"),
    "RV2": ("Review", "the author is the customer", "self.customer = self.order.customer"),
    "RV3": ("Review", "rating 1..5", "self.rating >= 1 and self.rating <= 5"),
    "PC1": ("PromoCode", "usage limit", "self.applications->size() <= self.usageLimit"),
    "PC2": ("PromoCode", "percentage 1..100", "self.discountPercent >= 1 and self.discountPercent <= 100"),
    "PC3": ("PromoApplication", "discount within the items",
            "self.discountAmount >= 0 and self.discountAmount <= "
            "self.order.items->collect(p | p.qty * p.price)->sum()"),
}


def obj(name, cls, **values):
    return [("OBJ", name, cls)] + [("SET", name, k, v) for k, v in values.items()]


def payment(order, name, amount, kind="payment", result="successful", method="card"):
    return obj(name, "Payment", amount=amount, kind=kind, result=result, method=method) + [("ADD", order, "payments", name)]


def base(tag, status="paid", total=300):
    rows = obj(f"{tag}-c", "Customer") + obj(tag, "Order", status=status, total=total, customer=f"{tag}-c")
    rows += obj(f"{tag}-i", "OrderItem", qty=2, price=150, order=tag) + [("ADD", tag, "items", f"{tag}-i")]
    return rows


CASES = []  # (description, commands, {code: (object, expected)})
r = base("a") + payment("a", "a1", 300, result="declined") + payment("a", "a2", 300)
CASES.append(("pickup: a declined and a successful attempt", r, {k: ("a", True) for k in ("PM1", "PM2", "PM3", "PM4", "TC")}))
r = base("b") + payment("b", "b1", 300, result="declined")
CASES.append(("status paid, but only a declined payment", r, {"PM3": ("b", False)}))
r = base("c") + payment("c", "c1", 300) + payment("c", "c2", 300)
CASES.append(("double charge", r, {"PM1": ("c", False)}))
r = base("d", "cancelled") + payment("d", "d1", 300) + payment("d", "d2", 400, kind="refund")
CASES.append(("refunded more than paid", r, {"PM2": ("d", False)}))
r = base("e", "cancelled") + payment("e", "e1", 300) + payment("e", "e2", 300, kind="refund", method="wallet")
CASES.append(("refund by another method", r, {"PM2": ("e", True), "PM4": ("e", False)}))
r = base("f", "delivered") + obj("f-r", "Review", rating=5, order="f", customer="f-c")
CASES.append(("a correct review", r, {k: ("f-r", True) for k in ("RV1", "RV2", "RV3")}))
r = base("g", "preparing") + obj("g-stranger", "Customer") + obj("g-r", "Review", rating=6, order="g", customer="g-stranger")
CASES.append(("stranger, undelivered order, rating 6", r, {k: ("g-r", False) for k in ("RV1", "RV2", "RV3")}))
r = base("h", total=270) + obj("h-code", "PromoCode", discountPercent=10, usageLimit=1) \
    + obj("h-app", "PromoApplication", discountAmount=30, order="h") \
    + [("SET", "h", "applications", "h-app"), ("SET", "h-app", "promoCode", "h-code"), ("ADD", "h-code", "applications", "h-app")]
CASES.append(("promo code with discount 30 (total 270)", r, {"TC": ("h", True), "PC1": ("h-code", True), "PC2": ("h-code", True),
                                                      "PC3": ("h-app", True)}))
r = base("i", total=300) + obj("i-code", "PromoCode", discountPercent=150, usageLimit=0) \
    + obj("i-app", "PromoApplication", discountAmount=500, order="i") \
    + [("SET", "i", "applications", "i-app"), ("SET", "i-app", "promoCode", "i-code"), ("ADD", "i-code", "applications", "i-app")]
CASES.append(("limit, percentage and discount exceeded", r, {"TC": ("i", False), "PC1": ("i-code", False),
                                                        "PC2": ("i-code", False), "PC3": ("i-app", False)}))

script = [("INV", code, ctx, expr) for code, (ctx, _n, expr) in INV.items()]
for _title, rows, expected in CASES:
    script += rows + [("CHECK", code, target) for code, (target, _v) in expected.items()]
out = [x.split("\t") for x in ocl(script, MODEL, CFG)]
bad_parse = [x for x in out if x[0] in ("PARSE", "ERROR") and x[2] != "ok"]
print(f"Invariants: {len(INV)}; not parsed: {len(bad_parse)}")
for x in bad_parse:
    print("   " + " ".join(x))
total = wrong = 0
for title, _rows, expected in CASES:
    results = []
    for code, (target, value) in expected.items():
        got = next((x[3] for x in out if x[:3] == ["CHECK", code, target]), "missing")
        total += 1
        wrong += got != str(value).lower()
        results.append(f"{code}={got}" + ("" if got == str(value).lower() else f" (expected {str(value).lower()}!)"))
    print(f"   {title:<48} {', '.join(results)}")
print(f"Checks: {total}; not as expected: {wrong}")

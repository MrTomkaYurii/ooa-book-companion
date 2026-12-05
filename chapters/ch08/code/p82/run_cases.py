"""Section 8.2. Runs the 94 checks generated from the analysis model (section 7.3) against delivery.py.

  python -I chapters/ch08/code/p82/run_cases.py [--post] [--inv] [-v]

Transitions (47) and refusals (24): a path of system operations from the initial catalogue through the controllers;
the abstract state (status, payment method, courier, actual time, payments) and the names of false preconditions are
checked. Negative snapshots (23): code objects are built from a snapshot of 7.3 bypassing the operations; it is checked
that checks.invariants returns exactly the expected name. The oracle of the tests is the analysis model.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "chapters/ch07/code/p73"))
CASES = json.loads((ROOT / "chapters/ch07/code/p73/generated/cases.json").read_text(encoding="utf-8"))["tests"]
ADDRESS = {"city": "Kyiv", "street": "Sichovykh Striltsiv", "building": "21"}


def catalog(m):
    uah = lambda x: m.Money(x, "UAH")  # noqa: E731
    pr1 = m.Merchant('Pizzeria "Terasa"', uah(200))
    pr2 = m.Merchant('Sushi "Wave"', uah(300))
    t = {"prod1": m.Product('Pizza "Margherita"', uah(180), pr1), "prod2": m.Product("Lemonade", uah(45), pr1),
         "prod3": m.Product('Set "Philadelphia"', uah(420), pr2)}
    pr1.products += [t["prod1"], t["prod2"]]
    pr2.products += [t["prod3"]]
    obj = {"c1": m.Customer("Olena"), "pr1": pr1, "pr2": pr2, **t, "cr1": m.Courier("Andrii"), "cr2": m.Courier("Iryna")}
    return obj


def abstract(o):
    pays = sorted((p.kind.value, p.amount.total) for p in o.payments)
    pat = {(): "none", (("payment", 225),): "payment", (("payment", 225), ("refund", 225)): "payment+refund"}
    return [o.status.value, o.payment_method.value, "cr" if o.delivery.courier else None,
            "yes" if o.delivery.actual_time else None, pat.get(tuple(pays), str(pays))]


def call(m, s, obj, name, args):
    a = {k: (obj[v[1:]] if isinstance(v, str) and v.startswith("@") else v) for k, v in args.items()}
    if name == "placeOrder":
        items = [(obj["prod1"], 1), (obj["prod2"], 1)]
        o = s.execute(s.checkout.place_order, obj["c1"], obj["pr1"], items, m.Address(**ADDRESS),
                       m.PaymentMethod(a.get("paymentMethod", "card")))
        obj["o1"] = o
        return
    o = a["order"]
    table = {"payOrder": (s.checkout.pay_order, ()),
             "paymentConfirmed": (s.payment.payment_confirmed, ("amount",)),
             "paymentDeclined": (s.payment.payment_declined, ("reason",)),
             "cancelUnpaid": (s.payment.cancel_unpaid, ()),
             "acceptOrder": (s.kitchen.accept_order, ()),
             "markReady": (s.kitchen.mark_ready, ()),
             "acceptAssignment": (s.delivery.accept_assignment, ("courier",)),
             "rejectAssignment": (s.delivery.reject_assignment, ("courier",)),
             "pickUpOrder": (s.delivery.pick_up_order, ("courier", "code")),
             "confirmDelivery": (s.delivery.confirm_delivery, ("code",)),
             "cancelOrder": (s.cancellation.cancel_order, ()),
             "cancelByOperator": (s.cancellation.cancel_by_operator, ("reason",))}
    f, params = table[name]
    s.execute(f, o, *[a[p] for p in params])


def from_snapshot(m, snap):
    """Code objects from a snapshot of section 7.3 (bypassing operations), for negative invariant checks."""
    o, links = snap["objects"], snap["links"]
    made = {}
    for oid, a in o.items():
        cls = a["class"]
        if cls == "Merchant":
            made[oid] = m.Merchant(a["name"], m.Money(**a["minOrder"]))
        elif cls == "Product":
            made[oid] = m.Product(a["name"], m.Money(**a["price"]))
        elif cls == "Customer":
            made[oid] = m.Customer(a["name"])
        elif cls == "Courier":
            made[oid] = m.Courier(a["name"])
        elif cls == "OrderItem":
            made[oid] = m.OrderItem(None, a["qty"], m.Money(**a["price"]))
        elif cls == "Delivery":
            made[oid] = m.Delivery(m.Address(**a["address"]), a["plannedTime"]["value"],
                                   actual_time=(a.get("actualTime") or {}).get("value"))
        elif cls == "Payment":
            made[oid] = m.Payment(m.Kind(a["kind"]), m.Money(**a["amount"]), a["time"]["value"])
        elif cls == "Order":
            o = object.__new__(m.Order)
            o.number, o.code = a["number"], a["code"]["value"]
            o.created_at = a["createdAt"]["value"]
            o.status, o.payment_method = m.Status(a["status"]), m.PaymentMethod(a["paymentMethod"])
            o.items, o.payments, o.delivery, o.customer, o.merchant = [], [], None, None, None
            made[oid] = o
    for a, role, b in links:
        x, y = made[a], made[b]
        if role == "items":
            x.items.append(y)
        elif role == "payments":
            x.payments.append(y)
        elif role == "delivery":
            x.delivery = y
        elif role == "customer":
            x.customer = y
        elif role == "merchant" and isinstance(x, m.Order):
            x.merchant = y
        elif role == "product":
            x.product = y
        elif role == "courier":
            x.courier = y
            y.deliveries.append(x)
    zs = [v for v in made.values() if isinstance(v, m.Order)]
    ks = [v for v in made.values() if isinstance(v, m.Courier)]
    return zs, ks


def run_case(m, checks, c):
    """True — the check passed; False — it failed (a defect is detected)."""
    try:
        if c["kind"] == "violation":
            import model_validate as mv
            k = c["snapshot"]
            if "status" in k:
                snap = mv.order_snapshot(k["status"], k["method"], k["courier"], k["actualTime"], k["payments"],
                                         k["plannedTime"])
            else:
                pert = mv.PERTURB[k["perturbations"]]
                base, f = pert if isinstance(pert, tuple) else (mv.BASE, pert)
                snap = mv.order_snapshot(*base.values(), extra=f)
            zs, ks = from_snapshot(m, snap)
            return checks.invariants(zs, ks) == [c["expected"]["violated"]]
        obj = catalog(m)
        s = m.System([obj["cr1"], obj["cr2"]])
        for name, args in c["path"]:
            call(m, s, obj, name, args)
        if abstract(obj["o1"]) != c["from"]:
            return False
        name, args = c["call"]
        if c["kind"] == "refusal":
            try:
                call(m, s, obj, name, args)
            except m.OperationRefused as e:
                return e.names == [c["expected"]["refusal"]]
            return False
        call(m, s, obj, name, args)
        return abstract(obj["o1"]) == c["expected"]["state"]
    except Exception:                       # a failure or a violated condition is a detection
        return False


def run_all(m, checks, cases=CASES):
    return [c for c in cases if not run_case(m, checks, c)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    import checks
    import delivery
    checks.POST, checks.INV = "--post" in sys.argv, "--inv" in sys.argv
    failed = run_all(delivery, checks)
    kinds = {}
    for c in CASES:
        kinds.setdefault(c["kind"], [0, 0])[0] += 1
    for c in failed:
        kinds[c["kind"]][1] += 1
    print(f"Checks: {len(CASES)}; failed: {len(failed)} (postconditions {'yes' if checks.POST else 'no'}, "
          f"invariants {'yes' if checks.INV else 'no'})")
    for k, (n, f) in kinds.items():
        print(f"  {k}: {n - f}/{n}")
    if "-v" in sys.argv:
        for c in failed:
            print("  FAILED:", json.dumps(c, ensure_ascii=False)[:200])


if __name__ == "__main__":
    main()

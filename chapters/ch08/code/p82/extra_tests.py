"""Section 8.2. Complementary checks added for surviving mutants (oracle D = C + these checks).

Each check closes one group of surviving mutants of table 8.x:
  d1 boundaries of the checkout preconditions (R1–R4) and boundary amounts;
  d2 a reason of one character (boundary of R2_reason);
  d3 two orders: different numbers and codes, invariants over the repository;
  d4 courier: a busy one does not accept a second assignment (R3_free), a released one does;
  d5 provider gateway: payment and refund requests (an interaction outside the analysis model);
  d6 planned delivery time = creation time + 45 min (an effect without a postcondition in the contract);
  d7 self-check of the oracle: a spoiled state must raise ContractViolation.
Run: python -I chapters/ch08/code/p82/extra_tests.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_cases  # noqa: E402

ADDR = run_cases.ADDRESS


def fresh(m):
    obj = run_cases.catalog(m)
    s = m.System([obj["cr1"], obj["cr2"]])
    return obj, s


def order(m, s, obj, items=None, method="card"):
    items = items if items is not None else [(obj["prod1"], 1), (obj["prod2"], 1)]
    return s.execute(s.checkout.place_order, obj["c1"], obj["pr1"], items, m.Address(**ADDR), m.PaymentMethod(method))


def refused(m, f, expected):
    try:
        f()
    except m.OperationRefused as e:
        return e.names == expected
    return False


def d1(m, checks):
    obj, s = fresh(m)
    ok = refused(m, lambda: order(m, s, obj, []), ["R1_notEmpty", "R4_minOrder"])
    ok &= refused(m, lambda: order(m, s, obj, [(obj["prod1"], 1), (obj["prod3"], 1)]), ["R2_oneMerchant"])
    ok &= refused(m, lambda: order(m, s, obj, [(obj["prod1"], 2), (obj["prod2"], 0)]), ["R3_positiveQty"])
    ok &= refused(m, lambda: order(m, s, obj, [(obj["prod2"], 1)]), ["R4_minOrder"])
    water = m.Product("Water", m.Money(20, "UAH"), obj["pr1"])
    o = order(m, s, obj, [(obj["prod1"], 1), (water, 1)])                     # exactly the minimum amount 200
    o2 = order(m, s, obj, [(obj["prod2"], 5)])                               # 45 × 5 = 225
    return ok and o.total_value() == 200 and o2.total_value() == 225


def d2(m, checks):
    obj, s = fresh(m)
    o = order(m, s, obj)
    s.execute(s.payment.payment_declined, o, "x")
    s.execute(s.payment.payment_confirmed, o, 225)
    s.execute(s.kitchen.accept_order, o)
    s.execute(s.cancellation.cancel_by_operator, o, "x")
    return o.status.value == "cancelled"


def d3(m, checks):
    obj, s = fresh(m)
    o1, o2 = order(m, s, obj), order(m, s, obj, method="cash")
    return (o1.number != o2.number and o1.code != o2.code and len(s.repository.orders) == 2
            and o1 in s.repository.orders and checks.invariants(s.repository.orders, s.couriers) == [])


def d4(m, checks):
    obj, s = fresh(m)
    cr = obj["cr1"]
    o1, o2 = order(m, s, obj, method="cash"), order(m, s, obj, method="cash")
    for o in (o1, o2):
        s.execute(s.kitchen.accept_order, o)
    s.execute(s.delivery.accept_assignment, o1, cr)
    ok = refused(m, lambda: s.execute(s.delivery.accept_assignment, o2, cr), ["R3_free"])
    s.execute(s.cancellation.cancel_by_operator, o1, "stop list")
    s.execute(s.delivery.accept_assignment, o2, cr)                  # a released courier accepts
    return ok and o2.delivery.courier is cr and o1.delivery not in cr.deliveries


def d5(m, checks):
    obj, s = fresh(m)
    o1 = order(m, s, obj)
    s.execute(s.checkout.pay_order, o1)
    s.execute(s.payment.payment_confirmed, o1, 225)
    s.execute(s.cancellation.cancel_order, o1)
    o2 = order(m, s, obj)
    s.execute(s.cancellation.cancel_order, o2)                    # unpaid: no refund
    o3 = order(m, s, obj)
    s.execute(s.payment.payment_confirmed, o3, 225)
    s.execute(s.kitchen.accept_order, o3)
    s.execute(s.cancellation.cancel_by_operator, o3, "stop list")
    return s.gateway.log == [("payment", o1.number), ("refund", o1.number), ("refund", o3.number)]


def d6(m, checks):
    obj, s = fresh(m)
    o = order(m, s, obj)
    return o.delivery.planned_time == "2026-11-28T12:45" and o.created_at == "2026-11-28T12:00"


def d7(m, checks):
    if not checks.INV:
        return True
    obj, s = fresh(m)
    o = order(m, s, obj)
    o.status = m.Status.delivered                                        # a state bypassing the operations
    try:
        s.execute(s.payment.payment_declined, order(m, s, obj), "x")
    except checks.ContractViolation:
        return True
    return False


TESTS = [d1, d2, d3, d4, d5, d6, d7]


def run_extra(m, checks):
    failed = []
    for t in TESTS:
        try:
            if not t(m, checks):
                failed.append(t.__name__)
        except Exception:
            failed.append(t.__name__)
    return failed


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    import checks
    import delivery
    checks.POST = checks.INV = True
    print("Failed:", run_extra(delivery, checks) or "none")

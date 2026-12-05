"""Exercise 3.3-4. The "Order" and "Payment" machines exchanging messages asynchronously.

  python solutions/ch03/3.3/two_machines.py

Each machine has its own FIFO queue. External sources: the payment provider (paymentConfirmed → payment
queue) and the order timer (after(15 min) → order queue). Messages between contexts:
OrderPaid (Payments → Order), orderCancelled (Order → Payments).
The script enumerates ALL processing orders (S5a, S5b and those in between) and checks in every final state the
invariant: the platform keeps the money if and only if the order is not cancelled.
The transition tables are taken from .puml.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
import sm_exec  # noqa: E402


def table(path):
    return {(t["src"], t["trigger"]): (t["dst"], t["effect"]) for t in sm_exec.load(path)[0]
            if t["src"] != "[*]" and t["dst"] != "[*]"}


ORDER = table(ROOT / "chapters/ch03/code/order_states_exec_v2.puml")
PAYMENT = table(HERE / "payment_states.puml")
NAIVE = {k: v for k, v in PAYMENT.items() if k[1] != "orderCancelled" and k[0] != "voided"}


def explore(payment_table, orders_scenario):
    start = ("created", "awaiting", (), (), tuple(orders_scenario["external"]), 0, 0)
    seen, final, stack = set(), {}, [(start, [])]
    while stack:
        state, path = stack.pop()
        if (state, ()) in seen:
            continue
        seen.add((state, ()))
        order, pay, qo, qp, pending, charged, refunded = state
        moves = []
        # an external event may reach its recipient's queue at any moment
        for i, (target, ev) in enumerate(pending):
            rest = pending[:i] + pending[i + 1:]
            nxt = (order, pay, qo + (ev,), qp, rest, charged, refunded) if target == "order"                 else (order, pay, qo, qp + (ev,), rest, charged, refunded)
            moves.append((f"arrived: {ev}", nxt))
        if qp:
            ev = qp[0]
            n_pay, n_qo, c, r, note = pay, qo, charged, refunded, "discarded"
            if ev == "paymentConfirmed":
                c += 1                      # the provider has already charged the money whatever the payment state
            if (pay, ev) in payment_table:
                n_pay, effect = payment_table[(pay, ev)]
                note = n_pay
                if "OrderPaid" in effect:
                    n_qo = qo + ("paymentConfirmed",)
                if "initiateRefund" in effect:
                    r += 1
            moves.append((f"Payment: {ev} → {note}", (order, n_pay, n_qo, qp[1:], pending, c, r)))
        if qo:
            ev = qo[0]
            n_order, n_qp, note = order, qp, "discarded"
            if (order, ev) in ORDER:
                n_order = ORDER[(order, ev)][0]
                note = n_order
                if n_order == "cancelled":
                    n_qp = qp + ("orderCancelled",)
            moves.append((f"Order: {ev} → {note}", (n_order, pay, qo[1:], n_qp, pending, charged, refunded)))
        if not moves:
            final.setdefault((order, pay, charged, refunded), path)
        for label, nxt in moves:
            stack.append((nxt, path + [label]))
    return len(seen), final


SCENARIOS = {
    "S5: time-out and payment confirmation at the same time": {"external": [("order", "after(15 min)"), ("payment", "paymentConfirmed")]},
    "the customer cancels while the payment is in flight": {"external": [("order", "cancel"), ("payment", "paymentConfirmed")]},
}
for name, table_name, tbl in (("with decision 3", "full payment machine", PAYMENT),
                              ("without decision 3", "the payment ignores cancellation", NAIVE)):
    print(f"===== {table_name} ({name})")
    for title, scenario in SCENARIOS.items():
        states, final = explore(tbl, scenario)
        print(f"== {title}: reachable configurations {states}, final results {len(final)}")
        for (order, pay, charged, refunded), path in sorted(final.items()):
            kept = charged - refunded
            ok = (kept > 0) == (order != "cancelled")
            print(f"   order={order:<10} payment={pay:<11} charged {charged}, refunds {refunded} → "
                  f"invariant {'holds' if ok else 'VIOLATED'}")
            for step in path:
                print(f"        {step}")

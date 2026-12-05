"""Exercise 6.3-1. All discarded "state × event" pairs of machine v6 and a decision on each.

  python solutions/ch06/6.3/matrix_decisions.py

The pairs are taken from the matrix of hsm.py check. The decisions are set by the rules below; the script
checks that every discarded pair has received a decision. Classes:
  ANSWER         — the event is a command: the state does not change, but the system must refuse with an explanation;
  LOG            — a signal for which there is nothing to do in this state: discard and record it;
  IDEMPOTENT     — a repeated message about an action already done: reply with success, no changes;
  OTHER CONTEXT  — the event must be handled by something other than the order machine;
  REGION         — the event is handled by the other orthogonal region: the cell does not mean a refusal.
"""
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.stdout.reconfigure(encoding="utf-8")
out = subprocess.run([sys.executable, str(ROOT / "tools/hsm.py"), "check",
                      str(ROOT / "chapters/ch06/code/p63/order_states_v6.puml"), "--model",
                      str(ROOT / "chapters/ch06/code/p62/domain_v5.puml")], capture_output=True, encoding="utf-8").stdout
lines = out.splitlines()
head = next(i for i, x in enumerate(lines) if x.strip().startswith("state |"))
events = [x.strip() for x in lines[head].split("|")][1:]
rejected = []
for x in lines[head + 1:]:
    cells = [c.strip() for c in x.split("|")]
    if len(cells) != len(events) + 1:
        break
    rejected += [(cells[0], e) for e, c in zip(events, cells[1:]) if c == "·"]

FINAL = {"cancelled", "delivered"}
COMMANDS = {"cancel": "to the customer or operator", "merchantAccepted": "to the merchant",
            "merchantMarkedReady": "to the merchant", "acceptAssignment": "to the courier",
            "rejectAssignment": "to the courier", "courierPickedUp": "to the courier", "confirmDelivery": "to the courier"}
DONE = {  # event → states in which it has already been done
    "merchantAccepted": {"preparing", "ready", "courierSearch", "courierAssigned", "handedToCourier", "delivered"},
    "merchantMarkedReady": {"ready", "handedToCourier", "delivered"},
    "acceptAssignment": {"courierAssigned"},
    "courierPickedUp": {"handedToCourier", "delivered"},
    "confirmDelivery": {"delivered"},
    "cancel": {"cancelled"},
    "paymentConfirmed": {"paid", "preparing", "ready", "handedToCourier", "delivered"},
}
REGION = {("preparing", "acceptAssignment"), ("preparing", "rejectAssignment"),
          ("ready", "acceptAssignment"), ("ready", "rejectAssignment"),
          ("courierSearch", "merchantMarkedReady"), ("courierAssigned", "merchantMarkedReady")}


def decide(state, event):
    if (state, event) in REGION:
        return "REGION", "handled by the other region"
    if event == "paymentConfirmed":
        if state == "cancelled":
            return "OTHER CONTEXT", "late payment: Payments refunds the money (ADR-0004)"
        if state in DONE[event]:
            return "IDEMPOTENT", "the provider repeated the confirmation"
        return "LOG", "no payment is expected in this state — check in Payments"
    if state in DONE.get(event, ()):
        return "IDEMPOTENT", f"already done — confirm {COMMANDS.get(event, '')} without repeating the effects"
    reason = "the order is closed" if state in FINAL else f"impossible in state \"{state}\""
    if event == "cancel" and state == "handedToCourier":
        reason = "the order is already on its way; suggest contacting support"
    return "ANSWER", f"refusal {COMMANDS[event]}: {reason}"


rows = [(s, e, *decide(s, e)) for s, e in rejected]
print(f"Discarded pairs in the v6 matrix: {len(rows)}; with a decision: {sum(bool(r[2]) for r in rows)}")
for kind, n in Counter(r[2] for r in rows).most_common():
    print(f"   {kind:<16}{n}")
table = ["| State | Event | Decision | Explanation |", "| --- | --- | --- | --- |"]
table += [f"| {s} | {e} | {k} | {why} |" for s, e, k, why in rows]
(HERE / "decisions.md").write_text("# Decisions on the discarded \"state × event\" pairs of machine v6\n\n"
                                   + "\n".join(table) + "\n", encoding="utf-8", newline="\n")
for s, e in (("handedToCourier", "cancel"), ("cancelled", "acceptAssignment")):
    r = next(r for r in rows if r[:2] == (s, e))
    print(f"{s} × {e}: {r[2]} — {r[3]}")

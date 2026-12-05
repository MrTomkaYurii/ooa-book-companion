"""Exercise 4.2-2. sm_exec scenarios for state machine version 3 and comparison of the matrices of versions 2 and 3.

  python solutions/ch04/4.2/scenarios_v3.py
"""
import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "solutions/ch03/3.3"))
sys.stdout.reconfigure(encoding="utf-8")
import sm_exec  # noqa: E402
from conformance_v2 import model_cell  # noqa: E402

V2 = ROOT / "chapters/ch03/code/order_states_exec_v2.puml"
V3 = ROOT / "chapters/ch04/code/p42/order_states_v3.puml"
READY = "merchantMarkedReady"
SCENARIOS_V3 = {
    "S1 successful delivery": [(5, "paymentConfirmed"), (7, "merchantAccepted"), (27, READY),
                            (30, "courierPickedUp"), (55, "confirmDelivery")],
    "S3 cancellation during cooking": [(5, "paymentConfirmed"), (6, "merchantAccepted"), (10, "cancel"),
                                          (26, READY)],
    "S6 courier before readiness": [(5, "paymentConfirmed"), (6, "merchantAccepted"), (20, "courierPickedUp"),
                                     (26, READY), (40, "confirmDelivery")],
}


def run(model, events):
    trans, behav = sm_exec.load(model)
    log = []
    m = sm_exec.Machine(trans, behav, lambda t, s: log.append(f"   t={t:>2} min  {s}"))
    m.run(events)
    return (m.timeline[-2][1] if m.done else m.state), m.done, log


print("== 1. Scenarios on version 3")
for name, events in SCENARIOS_V3.items():
    state, done, log = run(V3, events)
    print(f"-- {name}: " + ("machine terminated from state " if done else "remains in state ") + state)
    print("\n".join(log))
print("== The same S1 without the merchant event (a version 2 scenario on machine 3)")
state, done, _ = run(V3, [e for e in SCENARIOS_V3["S1 successful delivery"] if e[1] != READY])
print(f"   final state: {state}; terminated: {done}")

print("== 2. State × event matrices")
states = ["created", "paid", "preparing", "ready", "handedToCourier"]


def matrix(model):
    trans, behav = sm_exec.load(model)
    events = sorted({t["trigger"] for t in trans if t["trigger"] and t["src"] != "[*]"})
    cells = {}
    for s in states:
        for e in events:
            kind, target = model_cell(trans, behav, s, e)
            cells[(s, e)] = {"transition": target, "discarded": "—", "deferred": "defer"}[kind]
    return events, cells


(e2, m2), (e3, m3) = matrix(V2), matrix(V3)
for title, events, cells in (("version 2", e2, m2), ("version 3", e3, m3)):
    kinds = [("defer" if v == "defer" else "—" if v == "—" else "transition") for v in cells.values()]
    print(f"   {title}: events {len(events)}, cells {len(cells)}: transition {kinds.count('transition')}, "
          f"discarded {kinds.count('—')}, deferred {kinds.count('defer')}")
changed = [k for k in m2 if m2[k] != m3.get(k)]
print(f"   of the {len(m2)} common cells changed: {len(changed)}")
print(f"   new cells (column {', '.join(sorted(set(e3) - set(e2)))}):")
for s in states:
    print(f"      {s:<16} {m3[(s, READY)]}")
print("   completion transitions: version 2 — "
      + str([(t["src"], t["dst"]) for t in sm_exec.load(V2)[0] if not t["trigger"] and "[*]" not in (t["src"], t["dst"])])
      + "; version 3 — "
      + str([(t["src"], t["dst"]) for t in sm_exec.load(V3)[0] if not t["trigger"] and "[*]" not in (t["src"], t["dst"])]))

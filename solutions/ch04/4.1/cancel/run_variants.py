"""Exercise 4.1-3. Executes two variants of SR-21: who may cancel an order in which state."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "ch03/3.3"))
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(HERE.parents[3] / "tools"))
import sm_exec  # noqa: E402
import sm_guards  # noqa: E402

sm_guards.LITERALS |= {"customer", "operator"}
STATES = ["created", "paid", "preparing", "ready", "handedToCourier"]


def attempt(model, state, event, attrs):
    trans, behav = sm_exec.load(model)
    m = sm_guards.GuardedMachine(trans, behav, lambda *_: None, attrs)
    m.state = state
    m.put(1, event)
    m.step()
    return "cancelled" if m.done or m.state == "cancelled" else "—"


for title, model, events in (("A. guard", "cancel_guard.puml", {"customer": "cancel", "operator": "cancel"}),
                             ("B. separate event", "cancel_event.puml", {"customer": "cancel", "operator": "cancelByOperator"})):
    print(title)
    for who, event in events.items():
        print(f"   {who:<9} ({event}): " + "; ".join(f"{s} → {attempt(HERE / model, s, event, {'initiator': who})}" for s in STATES))
print("B, caller error: customer code sends «cancelByOperator» in state preparing →",
      attempt(HERE / "cancel_event.puml", "preparing", "cancelByOperator", {}))
try:
    attempt(HERE / "cancel_guard.puml", "preparing", "cancel", {})
except sm_guards.GuardError as e:
    print("A, caller error: the initiator was not passed →", e)

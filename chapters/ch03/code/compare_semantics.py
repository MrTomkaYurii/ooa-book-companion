"""Section 3.3. Compares the semantics of the model (sm_exec.py, PSSM-like) with the code order.py (section 2.3)
on scenario S4: the "cancel" event in the handedToCourier state.
Run from the project root: python chapters/ch03/code/compare_semantics.py
"""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ch02/code/p23"))
from order import InvalidTransition, Order  # noqa: E402

events = ["paymentConfirmed", "merchantAccepted", "courierPickedUp", "cancel", "confirmDelivery"]
order = Order("O-5")
print("Code order.py (section 2.3), the same events as in scenario S4:")
for ev in events:
    try:
        order.handle(ev)
        print(f"   {ev:<22} → {order.status.value}")
    except InvalidTransition as e:
        print(f"   {ev:<22} → EXCEPTION InvalidTransition ({e}); state unchanged: {order.status.value}")
print("Model (sm_exec.py): the \"cancel\" event in state handedToCourier is DISCARDED, execution continues")

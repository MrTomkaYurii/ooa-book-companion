"""Завдання 4.1-3. Виконання двох варіантів СВ-21: хто в якому стані може скасувати замовлення."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "ch03/3.3"))
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(HERE.parents[3] / "tools"))
import sm_exec_uk as sm_exec  # noqa: E402
import sm_guards  # noqa: E402

sm_guards.ЛІТЕРАЛИ |= {"клієнт", "оператор"}
STATES = ["створено", "оплачено", "готується", "готово", "переданоКурʼєру"]


def attempt(model, state, event, attrs):
    trans, behav = sm_exec.load(model)
    m = sm_guards.GuardedMachine(trans, behav, lambda *_: None, attrs)
    m.state = state
    m.put(1, event)
    m.step()
    return "скасовано" if m.done or m.state == "скасовано" else "—"


for title, model, events in (("А. сторожова умова", "cancel_guard.puml", {"клієнт": "скасувати", "оператор": "скасувати"}),
                             ("Б. окрема подія", "cancel_event.puml", {"клієнт": "скасувати", "оператор": "скасуватиОператором"})):
    print(title)
    for who, event in events.items():
        print(f"   {who:<9} ({event}): " + "; ".join(f"{s} → {attempt(HERE / model, s, event, {'ініціатор': who})}" for s in STATES))
print("Б, помилка викликача: клієнтський код надсилає «скасуватиОператором» у стані готується →",
      attempt(HERE / "cancel_event.puml", "готується", "скасуватиОператором", {}))
try:
    attempt(HERE / "cancel_guard.puml", "готується", "скасувати", {})
except sm_guards.ПомилкаУмови as e:
    print("А, помилка викликача: ініціатора не передано →", e)

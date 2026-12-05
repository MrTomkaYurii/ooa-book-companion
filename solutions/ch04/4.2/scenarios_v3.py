"""Завдання 4.2-2. Сценарії sm_exec для автомата версії 3 і порівняння матриць версій 2 і 3.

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
import sm_exec_uk as sm_exec  # noqa: E402
from conformance_v2 import model_cell  # noqa: E402

V2 = ROOT / "chapters/ch03/code/frozen-uk/order_states_exec_v2.puml"
V3 = ROOT / "chapters/ch04/code/p42-uk/order_states_v3.puml"
READY = "продавецьПозначивГотовим"
SCENARIOS_V3 = {
    "С1 успішна доставка": [(5, "платіжПідтверджено"), (7, "продавецьПрийняв"), (27, READY),
                            (30, "курʼєрЗабрав"), (55, "підтвердитиДоставку")],
    "С3 скасування під час приготування": [(5, "платіжПідтверджено"), (6, "продавецьПрийняв"), (10, "скасувати"),
                                          (26, READY)],
    "С6 курʼєр раніше за готовність": [(5, "платіжПідтверджено"), (6, "продавецьПрийняв"), (20, "курʼєрЗабрав"),
                                     (26, READY), (40, "підтвердитиДоставку")],
}


def run(model, events):
    trans, behav = sm_exec.load(model)
    log = []
    m = sm_exec.Machine(trans, behav, lambda t, s: log.append(f"   t={t:>2} хв  {s}"))
    m.run(events)
    return (m.timeline[-2][1] if m.done else m.state), m.done, log


print("== 1. Сценарії на версії 3")
for name, events in SCENARIOS_V3.items():
    state, done, log = run(V3, events)
    print(f"-- {name}: " + ("автомат завершено зі стану " if done else "залишився у стані ") + state)
    print("\n".join(log))
print("== Той самий С1 без події продавця (сценарій версії 2 на автоматі 3)")
state, done, _ = run(V3, [e for e in SCENARIOS_V3["С1 успішна доставка"] if e[1] != READY])
print(f"   кінцевий стан: {state}; завершено: {done}")

print("== 2. Матриці «стан × подія»")
states = ["створено", "оплачено", "готується", "готово", "переданоКурʼєру"]


def matrix(model):
    trans, behav = sm_exec.load(model)
    events = sorted({t["trigger"] for t in trans if t["trigger"] and t["src"] != "[*]"})
    cells = {}
    for s in states:
        for e in events:
            kind, target = model_cell(trans, behav, s, e)
            cells[(s, e)] = {"перехід": target, "відкинуто": "—", "відкладено": "відкл."}[kind]
    return events, cells


(e2, m2), (e3, m3) = matrix(V2), matrix(V3)
for title, events, cells in (("версія 2", e2, m2), ("версія 3", e3, m3)):
    kinds = [("відкл." if v == "відкл." else "—" if v == "—" else "перехід") for v in cells.values()]
    print(f"   {title}: подій {len(events)}, клітинок {len(cells)}: перехід {kinds.count('перехід')}, "
          f"відкинуто {kinds.count('—')}, відкладено {kinds.count('відкл.')}")
changed = [k for k in m2 if m2[k] != m3.get(k)]
print(f"   зі спільних {len(m2)} клітинок змінилося: {len(changed)}")
print(f"   нові клітинки (стовпець {', '.join(sorted(set(e3) - set(e2)))}):")
for s in states:
    print(f"      {s:<16} {m3[(s, READY)]}")
print("   переходи за подією завершення: версія 2 — "
      + str([(t["src"], t["dst"]) for t in sm_exec.load(V2)[0] if not t["trigger"] and "[*]" not in (t["src"], t["dst"])])
      + "; версія 3 — "
      + str([(t["src"], t["dst"]) for t in sm_exec.load(V3)[0] if not t["trigger"] and "[*]" not in (t["src"], t["dst"])]))

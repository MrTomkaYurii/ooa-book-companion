"""Завдання 6.3-3 (призупинення з історією) і 6.3-4 (join замість умови oclIsInState).

  python solutions/ch06/6.3/history_join.py

Для глибокої історії клас Run книжкового hsm.py розширено: перед виходом зі складеного стану
запамʼятовується вся активна конфігурація під ним, а перехід у X[H*] тимчасово підставляє збережені
стани як початкові в усіх вкладених регіонах.
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
import hsm_uk as hsm  # noqa: E402
from model_evolution_uk import parse_domain  # noqa: E402

P63 = ROOT / "chapters/ch06/code/p63-uk"
DOMAIN = ROOT / "chapters/ch06/code/p62-uk/domain_v5.puml"
STATUSES = set(parse_domain(DOMAIN)["enums"]["СтатусЗамовлення"])
V6 = (P63 / "order_states_v6.puml").read_text(encoding="utf-8")


class DeepRun(hsm.Run):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.deep = {}

    def exit(self, name):
        if name in self.active and self.m.states[name].composite:
            self.deep[name] = {s for s in self.active if s != name and name in self.m.ancestors(s)}
        super().exit(name)

    def fire(self, t):
        if "[H*]" not in t.dst:
            return super().fire(t)
        target = t.dst.split("[")[0]
        saved = self.deep.get(target, set())
        replaced = []
        for rg in self.m.regions:
            child = next((s.name for s in rg.states if s.name in saved), None)
            if child:
                replaced.append((rg, rg.initial))
                rg.initial = (child, [], 0, "")
        original, t.dst = t.dst, target
        try:
            super().fire(t)
        finally:
            t.dst = original
            for rg, initial in replaced:
                rg.initial = initial


def run(path, scenario, cls):
    machine = hsm.Machine(path)
    r = cls(machine, scenario.get("контекст", {}))
    r.STATUSES = None
    first = machine.top.initial[3]
    for time, event in scenario["події"]:
        r.advance(time)
        if not r.started and event == first:
            r.start(event)
            continue
        r.dispatch(event)
    return r


def leaves(entry, machine_states):
    return ", ".join(s for s in entry["конфігурація"] if not machine_states[s].composite) or "—"


def write(name, text):
    (HERE / name).write_text(text, encoding="utf-8", newline="\n")
    return HERE / name


def sub(text, old, new, count=1):
    assert text.count(old) == count, old
    return text.replace(old, new)


# ---------------- завдання 3 ----------------
print("===== Завдання 3. Призупинення з історією")
BEFORE = [[0, "оформити"], [2, "платіжПідтверджено"], [5, "продавецьПрийняв"]]
CASES = {
    "курʼєра призначено, страва готова": [[6, "прийнятиПризначення"], [8, "продавецьПозначивГотовим"]],
    "курʼєра призначено, ще готується": [[6, "прийнятиПризначення"]],
    "страва готова, курʼєра ще шукають": [[6, "продавецьПозначивГотовим"]],
}
for kind in ("H", "H*"):
    model = write(f"order_states_suspend_{'deep' if kind == 'H*' else 'shallow'}.puml",
                  sub(V6, "доставлено --> [*]\n", "Виконання --> Призупинено : призупинити\n"
                      f"Призупинено --> Виконання[{kind}] : відновити\nдоставлено --> [*]\n"))
    print(f"-- {'глибока' if kind == 'H*' else 'неглибока'} історія [{kind}]"
          + (" (DeepRun)" if kind == "H*" else " (hsm.py без змін)"))
    for title, middle in CASES.items():
        sc = {"контекст": {"спосібОплати": "картка"},
              "події": BEFORE + middle + [[10, "призупинити"], [15, "відновити"]]}
        r = run(model, sc, DeepRun if kind == "H*" else hsm.Run)
        before = next(e for e in reversed(r.events_log) if e["подія"] not in ("призупинити", "відновити")
                      and e["час"] < 10)
        after = r.events_log[-1]
        same = set(before["конфігурація"]) == set(after["конфігурація"])
        print(f"   {title:<36} до: {leaves(before, r.m.states):<36} після: {leaves(after, r.m.states):<36} "
              + ("відновлено" if same else "ВТРАЧЕНО"))
sc = {"контекст": {"спосібОплати": "картка"},
      "події": BEFORE + [[6, "призупинити"], [7, "прийнятиПризначення"], [9, "відновити"]]}
r = run(HERE / "order_states_suspend_deep.puml", sc, DeepRun)
print("   курʼєр відповідає під час призупинення: "
      + next(e for e in r.events_log if e["подія"] == "прийнятиПризначення")["результат"]
      + "; після відновлення: " + leaves(r.events_log[-1], r.m.states))
print("   дії під час призупинення й відновлення (перший випадок): ")
r = run(HERE / "order_states_suspend_deep.puml",
        {"контекст": {"спосібОплати": "картка"},
         "події": BEFORE + CASES["курʼєра призначено, ще готується"] + [[10, "призупинити"], [15, "відновити"]]}, DeepRun)
for e in r.events_log[-2:]:
    print(f"      {e['подія']}: {', '.join(e['дії']) or 'немає'}")

# ---------------- завдання 4 ----------------
print("===== Завдання 4. join замість умови oclIsInState")
JOIN_A = sub(V6, "Виконання --> переданоКурʼєру : курʼєрЗабрав [oclIsInState(готово) and oclIsInState(курʼєрПризначений)]\n",
             "Виконання --> переданоКурʼєру\n")
JOIN_A = sub(JOIN_A, "  готується --> готово : продавецьПозначивГотовим\n",
             "  готується --> [*] : продавецьПозначивГотовим\n")
JOIN_A = sub(JOIN_A, "  пошукКурʼєра --> курʼєрПризначений : прийнятиПризначення / закріпитиКурʼєра\n",
             "  пошукКурʼєра --> курʼєрПризначений : прийнятиПризначення / закріпитиКурʼєра\n"
             "  курʼєрПризначений --> [*] : курʼєрЗабрав\n")
JOIN_B = sub(JOIN_A, "  готується --> [*] : продавецьПозначивГотовим\n",
             "  готується --> готово : продавецьПозначивГотовим\n  готово --> [*] : курʼєрЗабрав\n")
for label, text in (("A: кухня завершується за «позначити готовим» (стану «готово» немає)", JOIN_A),
                    ("B: обидва регіони завершуються за «курʼєрЗабрав»", JOIN_B)):
    path = write(f"order_states_join_{label[0].lower()}.puml", text)
    print(f"-- варіант {label}")
    for command in (["check", path], ["diff", P63 / "order_states_v6.puml", path, *sorted(P63.glob("ш*.json"))]):
        out = subprocess.run([sys.executable, str(ROOT / "tools/hsm_uk.py"), *map(str, command), "--model", str(DOMAIN)],
                             capture_output=True, encoding="utf-8").stdout.strip().splitlines()
        notes = [x.strip() for x in out if x.strip().startswith("[") or "розбіжн" in x.lower() or "ш" == x.strip()[:1]]
        print(f"   hsm {command[0]}: {out[-1]}")
        for x in notes[:-1][:8]:
            print("      " + x[:170])
    machine = hsm.Machine(path)
    print(f"   станів {len(machine.states)}, переходів {len(machine.trans)}")
    for title, events in (("курʼєр забирає ДО готовності",
                           [[6, "прийнятиПризначення"], [8, "курʼєрЗабрав"], [10, "продавецьПозначивГотовим"]]),
                          ("готово, курʼєра ще немає, «забрав»",
                           [[8, "продавецьПозначивГотовим"], [9, "курʼєрЗабрав"], [10, "прийнятиПризначення"],
                            [11, "курʼєрЗабрав"]])):
        r = run(path, {"контекст": {"спосібОплати": "картка"}, "події": BEFORE + events}, hsm.Run)
        trail = "; ".join(f"{e['подія']}→{e['результат']}" for e in r.events_log
                          if e["подія"] in ("курʼєрЗабрав", "продавецьПозначивГотовим") or "завершення" in e["подія"])
        print(f"   {title}: {trail}")
        print(f"      кінцева конфігурація: {leaves(r.events_log[-1], r.m.states)}")

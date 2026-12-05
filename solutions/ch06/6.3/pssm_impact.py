"""Чи змінює виправлення PssmRun поведінку моделей книги та варіантів із завдання 6.3-4.

  python solutions/ch06/6.3/pssm_impact.py   (після history_join.py, який створює варіанти A і B)
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")
import hsm_uk as hsm  # noqa: E402
from pssm_run import PssmRun  # noqa: E402

P63 = ROOT / "chapters/ch06/code/p63-uk"
MODELS = {"v6": P63 / "order_states_v6.puml", "варіант A": HERE / "order_states_join_a.puml",
          "варіант B": HERE / "order_states_join_b.puml"}


def run(path, scenario, cls):
    machine = hsm.Machine(path)
    r = cls(machine, scenario.get("контекст", {}))
    first = machine.top.initial[3]
    for time, event in scenario["події"]:
        r.advance(time)
        if not r.started and event == first:
            r.start(event)
        else:
            r.dispatch(event)
    return r


def view(r):
    return [(e["подія"], e["результат"], tuple(e["дії"]), tuple(e["конфігурація"])) for e in r.events_log]


files = sorted(P63.glob("*.json"))
files = [f for f in files if "події" in json.loads(f.read_text(encoding="utf-8"))]
for label, path in MODELS.items():
    changed = [f.stem for f in files
               if view(run(path, json.loads(f.read_text(encoding="utf-8")), hsm.Run))
               != view(run(path, json.loads(f.read_text(encoding="utf-8")), PssmRun))]
    print(f"{label}: сценаріїв книги {len(files)}, поведінка змінюється в {len(changed)} {changed or ''}")

BEFORE = [[0, "оформити"], [2, "платіжПідтверджено"], [5, "продавецьПрийняв"]]
EXTRA = (("курʼєр забирає ДО готовності",
          [[6, "прийнятиПризначення"], [8, "курʼєрЗабрав"], [10, "продавецьПозначивГотовим"]]),
         ("готово, курʼєра ще немає, «забрав»",
          [[8, "продавецьПозначивГотовим"], [9, "курʼєрЗабрав"], [10, "прийнятиПризначення"],
           [11, "курʼєрЗабрав"]]))
for label, path in MODELS.items():
    print(f"-- {label}")
    for title, events in EXTRA:
        for cls, engine in ((hsm.Run, "hsm.py "), (PssmRun, "PssmRun")):
            r = run(path, {"контекст": {"спосібОплати": "картка"}, "події": BEFORE + events}, cls)
            trail = "; ".join(f"{e['подія']}→{e['результат']}" for e in r.events_log[3:])
            leaves = [s for s in r.events_log[-1]["конфігурація"] if not r.m.states[s].composite]
            print(f"   {title} [{engine}]: {trail}")
            print(f"      кінець: {', '.join(leaves)}; у черзі відкладених: {r.deferred or 'нічого'}")

print("===== hsm diff v6 ↔ варіанти з виправленим вибором переходів")
original, hsm.Run = hsm.Run, PssmRun
for label in ("варіант A", "варіант B"):
    sys.argv = ["hsm_uk.py", "diff", str(MODELS["v6"]), str(MODELS[label]), *map(str, sorted(P63.glob("ш*.json"))),
                "--model", str(ROOT / "chapters/ch06/code/p62-uk/domain_v5.puml")]
    print(f"-- {label}")
    try:
        hsm.main()
    except SystemExit:
        pass
hsm.Run = original

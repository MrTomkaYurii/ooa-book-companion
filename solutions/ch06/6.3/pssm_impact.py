"""Does the PssmRun fix change the behaviour of the book's models and of the variants from exercise 6.3-4?

  python solutions/ch06/6.3/pssm_impact.py   (after history_join.py, which creates variants A and B)
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")
import hsm as hsm  # noqa: E402
from pssm_run import PssmRun  # noqa: E402

P63 = ROOT / "chapters/ch06/code/p63"
MODELS = {"v6": P63 / "order_states_v6.puml", "variant A": HERE / "order_states_join_a.puml",
          "variant B": HERE / "order_states_join_b.puml"}


def run(path, scenario, cls):
    machine = hsm.Machine(path)
    r = cls(machine, scenario.get("context", {}))
    first = machine.top.initial[3]
    for time, event in scenario["events"]:
        r.advance(time)
        if not r.started and event == first:
            r.start(event)
        else:
            r.dispatch(event)
    return r


def view(r):
    return [(e["event"], e["result"], tuple(e["actions"]), tuple(e["configuration"])) for e in r.events_log]


files = sorted(P63.glob("*.json"))
files = [f for f in files if "events" in json.loads(f.read_text(encoding="utf-8"))]
for label, path in MODELS.items():
    changed = [f.stem for f in files
               if view(run(path, json.loads(f.read_text(encoding="utf-8")), hsm.Run))
               != view(run(path, json.loads(f.read_text(encoding="utf-8")), PssmRun))]
    print(f"{label}: scenarios of the book {len(files)}, behaviour changes in {len(changed)} {changed or ''}")

BEFORE = [[0, "place"], [2, "paymentConfirmed"], [5, "merchantAccepted"]]
EXTRA = (("the courier picks up BEFORE it is ready",
          [[6, "acceptAssignment"], [8, "courierPickedUp"], [10, "merchantMarkedReady"]]),
         ("ready, no courier yet, \"picked up\"",
          [[8, "merchantMarkedReady"], [9, "courierPickedUp"], [10, "acceptAssignment"],
           [11, "courierPickedUp"]]))
for label, path in MODELS.items():
    print(f"-- {label}")
    for title, events in EXTRA:
        for cls, engine in ((hsm.Run, "hsm.py "), (PssmRun, "PssmRun")):
            r = run(path, {"context": {"paymentMethod": "card"}, "events": BEFORE + events}, cls)
            trail = "; ".join(f"{e['event']}→{e['result']}" for e in r.events_log[3:])
            leaves = [s for s in r.events_log[-1]["configuration"] if not r.m.states[s].composite]
            print(f"   {title} [{engine}]: {trail}")
            print(f"      end: {', '.join(leaves)}; in the deferred queue: {r.deferred or 'nothing'}")

print("===== hsm diff v6 ↔ variants with the corrected transition selection")
original, hsm.Run = hsm.Run, PssmRun
for label in ("variant A", "variant B"):
    sys.argv = ["hsm.py", "diff", str(MODELS["v6"]), str(MODELS[label]), *map(str, sorted(P63.glob("w*.json"))),
                "--model", str(ROOT / "chapters/ch06/code/p62/domain_v5.puml")]
    print(f"-- {label}")
    try:
        hsm.main()
    except SystemExit:
        pass
hsm.Run = original

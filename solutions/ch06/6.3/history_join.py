"""Exercises 6.3-3 (suspension with history) and 6.3-4 (join instead of the oclIsInState guard).

  python solutions/ch06/6.3/history_join.py

For deep history the Run class of the book's hsm.py is extended: before a composite state is exited, the whole
active configuration below it is remembered, and a transition to X[H*] temporarily substitutes the saved
states as the initial ones in all nested regions.
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
import hsm as hsm  # noqa: E402
from model_evolution import parse_domain  # noqa: E402

P63 = ROOT / "chapters/ch06/code/p63"
DOMAIN = ROOT / "chapters/ch06/code/p62/domain_v5.puml"
STATUSES = set(parse_domain(DOMAIN)["enums"]["OrderStatus"])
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
    r = cls(machine, scenario.get("context", {}))
    r.STATUSES = None
    first = machine.top.initial[3]
    for time, event in scenario["events"]:
        r.advance(time)
        if not r.started and event == first:
            r.start(event)
            continue
        r.dispatch(event)
    return r


def leaves(entry, machine_states):
    return ", ".join(s for s in entry["configuration"] if not machine_states[s].composite) or "—"


def write(name, text):
    (HERE / name).write_text(text, encoding="utf-8", newline="\n")
    return HERE / name


def sub(text, old, new, count=1):
    assert text.count(old) == count, old
    return text.replace(old, new)


# ---------------- exercise 3 ----------------
print("===== Exercise 3. Suspension with history")
BEFORE = [[0, "place"], [2, "paymentConfirmed"], [5, "merchantAccepted"]]
CASES = {
    "courier assigned, dish ready": [[6, "acceptAssignment"], [8, "merchantMarkedReady"]],
    "courier assigned, still preparing": [[6, "acceptAssignment"]],
    "dish ready, courier still sought": [[6, "merchantMarkedReady"]],
}
for kind in ("H", "H*"):
    model = write(f"order_states_suspend_{'deep' if kind == 'H*' else 'shallow'}.puml",
                  sub(V6, "delivered --> [*]\n", "Execution --> Suspended : suspend\n"
                      f"Suspended --> Execution[{kind}] : resume\nдоставлено --> [*]\n"))
    print(f"-- {'deep' if kind == 'H*' else 'shallow'} history [{kind}]"
          + (" (DeepRun)" if kind == "H*" else " (hsm.py unchanged)"))
    for title, middle in CASES.items():
        sc = {"context": {"paymentMethod": "card"},
              "events": BEFORE + middle + [[10, "suspend"], [15, "resume"]]}
        r = run(model, sc, DeepRun if kind == "H*" else hsm.Run)
        before = next(e for e in reversed(r.events_log) if e["event"] not in ("suspend", "resume")
                      and e["time"] < 10)
        after = r.events_log[-1]
        same = set(before["configuration"]) == set(after["configuration"])
        print(f"   {title:<36} before: {leaves(before, r.m.states):<36} after: {leaves(after, r.m.states):<36} "
              + ("restored" if same else "LOST"))
sc = {"context": {"paymentMethod": "card"},
      "events": BEFORE + [[6, "suspend"], [7, "acceptAssignment"], [9, "resume"]]}
r = run(HERE / "order_states_suspend_deep.puml", sc, DeepRun)
print("   the courier replies during the suspension: "
      + next(e for e in r.events_log if e["event"] == "acceptAssignment")["result"]
      + "; after resuming: " + leaves(r.events_log[-1], r.m.states))
print("   actions during suspension and resumption (first case): ")
r = run(HERE / "order_states_suspend_deep.puml",
        {"context": {"paymentMethod": "card"},
         "events": BEFORE + CASES["courier assigned, still preparing"] + [[10, "suspend"], [15, "resume"]]}, DeepRun)
for e in r.events_log[-2:]:
    print(f"      {e['event']}: {', '.join(e['actions']) or 'none'}")

# ---------------- exercise 4 ----------------
print("===== Exercise 4. join instead of the oclIsInState guard")
JOIN_A = sub(V6, "Execution --> handedToCourier : courierPickedUp [oclIsInState(ready) and oclIsInState(courierAssigned)]\n",
             "Execution --> handedToCourier\n")
JOIN_A = sub(JOIN_A, "  preparing --> ready : merchantMarkedReady\n",
             "  preparing --> [*] : merchantMarkedReady\n")
JOIN_A = sub(JOIN_A, "  courierSearch --> courierAssigned : acceptAssignment / bindCourier\n",
             "  courierSearch --> courierAssigned : acceptAssignment / bindCourier\n"
             "  courierAssigned --> [*] : courierPickedUp\n")
JOIN_B = sub(JOIN_A, "  preparing --> [*] : merchantMarkedReady\n",
             "  preparing --> ready : merchantMarkedReady\n  ready --> [*] : courierPickedUp\n")
for label, text in (("A: the kitchen completes on markReady (there is no \"ready\" state)", JOIN_A),
                    ("B: both regions complete on courierPickedUp", JOIN_B)):
    path = write(f"order_states_join_{label[0].lower()}.puml", text)
    print(f"-- variant {label}")
    for command in (["check", path], ["diff", P63 / "order_states_v6.puml", path, *sorted(P63.glob("w*.json"))]):
        out = subprocess.run([sys.executable, str(ROOT / "tools/hsm.py"), *map(str, command), "--model", str(DOMAIN)],
                             capture_output=True, encoding="utf-8").stdout.strip().splitlines()
        notes = [x.strip() for x in out if x.strip().startswith("[") or "diverg" in x.lower() or "w" == x.strip()[:1]]
        print(f"   hsm {command[0]}: {out[-1]}")
        for x in notes[:-1][:8]:
            print("      " + x[:170])
    machine = hsm.Machine(path)
    print(f"   states {len(machine.states)}, transitions {len(machine.trans)}")
    for title, events in (("the courier picks up BEFORE it is ready",
                           [[6, "acceptAssignment"], [8, "courierPickedUp"], [10, "merchantMarkedReady"]]),
                          ("ready, no courier yet, \"picked up\"",
                           [[8, "merchantMarkedReady"], [9, "courierPickedUp"], [10, "acceptAssignment"],
                            [11, "courierPickedUp"]])):
        r = run(path, {"context": {"paymentMethod": "card"}, "events": BEFORE + events}, hsm.Run)
        trail = "; ".join(f"{e['event']}→{e['result']}" for e in r.events_log
                          if e["event"] in ("courierPickedUp", "merchantMarkedReady") or "completion" in e["event"])
        print(f"   {title}: {trail}")
        print(f"      final configuration: {leaves(r.events_log[-1], r.m.states)}")

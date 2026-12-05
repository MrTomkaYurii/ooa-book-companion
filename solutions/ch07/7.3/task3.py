"""Exercise 7.3-3. State abstraction with the flag "actual time earlier than planned".

  python solutions/ch07/7.3/task3.py

The book's model v7. The planned time is the creation time + 45 min, the executor's clock moves 5 min per step.
Two searches: (a) system operations only; (b) with the environment event "60 min passed" added.
So that the time event does not vanish as a loop, in (b) the abstract state remembers whether the planned time has passed.
"""
import copy
import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "chapters/ch07/code/p73"))
import model_validate as mv  # noqa: E402
from ocl_mini import Ref  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
mv.OCL, mv.CT = mv.VERSIONS["v7"]
model, contracts, _ = mv.load()
cmap = {c.name: c for c in contracts}


def planned_and_actual(w):
    delivery = w.nav(Ref("o1"), "delivery", False)
    attrs = w.objs[delivery.oid]["attrs"]
    read = lambda name: attrs.get(name) and dt.datetime.fromisoformat(attrs[name]["value"])
    return read("plannedTime"), read("actualTime")


def abstract(w):
    key = mv.abstract(w)
    planned, actual = planned_and_actual(w)
    flag = None if actual is None else ("earlier than planned" if actual < planned else "not earlier than planned")
    return key[:3] + (flag,) + key[4:]


def explore(waiting):
    roots = []
    for method in ("card", "cash", "wallet"):
        w = mv.World(model, copy.deepcopy(mv.SNAP0), mv.CLOCK0, 5)
        args = {"customer": Ref("c1"), "merchant": Ref("pr1"),
                "items": [{"product": Ref("prod1"), "qty": 1}, {"product": Ref("prod2"), "qty": 1}],
                "address": {"city": "Kyiv", "street": "Sichovykh Striltsiv", "building": "21"}, "paymentMethod": method}
        _, w2, _ = mv.step(w, cmap["placeOrder"], args)
        oid = next(o for o in w2.objs if w2.objs[o]["cls"] == "Order")
        if oid != "o1":
            w2.objs["o1"] = w2.objs.pop(oid)
            w2.links = {(i, "o1" if a == oid else a, "o1" if b == oid else b) for (i, a, b) in w2.links}
        roots.append(w2)

    def identity(w):
        planned, _ = planned_and_actual(w)
        return abstract(w) + ((w.clock >= planned,) if waiting else ())

    seen, queue, notes = {}, [], []
    for w in roots:
        seen[identity(w)] = w
        queue.append(w)
    while queue:
        w = queue.pop(0)
        successors = []
        for name, args in mv.calls(w):
            failed, w2, found = mv.step(w, cmap[name], args)
            if not failed:
                notes += found
                successors.append(w2)
        if waiting and w.clock < planned_and_actual(w)[0]:
            later = w.snapshot()
            later.clock += dt.timedelta(minutes=60)
            successors.append(later)
        for w2 in successors:
            if identity(w2) not in seen:
                seen[identity(w2)] = w2
                queue.append(w2)
    return {abstract(w) for w in seen.values()}, len(seen), notes


admissible = set()
for status in mv.STATUSES:
    for method in ("card", "cash"):
        for courier in (None, "cr1"):
            for actual in (None, "12:30", "13:30", "11:00"):
                for payments in mv.PAYMENTS:
                    snap = mv.order_snapshot(status, method, courier, actual, payments, "12:45")
                    if not mv.violations(model, snap):
                        flag = None if actual is None else ("earlier than planned" if actual < "12:45" else "not earlier than planned")
                        admissible.add((status, method, "cr" if courier else None, flag, payments))

fold = lambda states: {(s, "card" if m == "wallet" else m, c, f, p) for s, m, c, f, p in states}
print(f"valid abstract states in the space (with actual time 12:30, 13:30, 11:00): {len(admissible)}")
for waiting, title in ((False, "(a) operations only"), (True, "(b) operations and \"60 min passed\"")):
    states, nodes, notes = explore(waiting)
    reach = fold(states)
    print(f"== {title}: abstract states {len(states)} (search nodes {nodes}; after wallet≡card {len(reach)}); "
          f"findings {len(notes)}")
    print(f"   common with the valid {len(reach & admissible)}; reachable but invalid {len(reach - admissible)}; "
          f"valid but unreachable {len(admissible - reach)}")
    for state in sorted(admissible - reach, key=str):
        print("      ", state)

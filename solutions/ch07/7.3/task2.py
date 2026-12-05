"""Exercise 7.3-2. Space and reachability for two orders with shared couriers.

  python solutions/ch07/7.3/task2.py   (a few minutes)

The book's model v7 (delivery_v7.ocl, contracts_v6.ct). The steps are performed by mv.step unchanged. Both orders
have the same cart (225 UAH) and card or cash payment (a wallet is equivalent to a card).
The abstract state of an order here includes WHICH courier is assigned.
"""
import contextlib
import copy
import io
import itertools
import json
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P73 = ROOT / "chapters/ch07/code/p73"
sys.path.insert(0, str(P73))
import model_validate as mv  # noqa: E402
from ocl_mini import Ref  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
mv.OCL, mv.CT = mv.VERSIONS["v7"]
ORDERS = ("o1", "o2")
METHODS = ("card", "cash")


def abstract_order(w, oid):
    key = mv.abstract(w, oid)
    delivery = w.nav(Ref(oid), "delivery", False)
    courier = w.nav(delivery, "courier", False) if delivery else None
    return key[:2] + (courier.oid if courier else None,) + key[3:]


def abstract(w):
    return tuple(abstract_order(w, o) for o in ORDERS if o in w.objs)


def calls_for(w, oid):
    view = SimpleNamespace(objs={"o1": w.objs[oid]})
    return [(name, {**args, "order": Ref(oid)}) for name, args in mv.calls(view)]


def place(w, contract, method, oid):
    args = {"customer": Ref("c1"), "merchant": Ref("pr1"),
            "items": [{"product": Ref("prod1"), "qty": 1}, {"product": Ref("prod2"), "qty": 1}],
            "address": {"city": "Kyiv", "street": "Sichovykh Striltsiv", "building": "21"}, "paymentMethod": method}
    failed, w2, notes = mv.step(w, contract, args)
    assert not failed
    new = next(o for o in w2.objs if w2.objs[o]["cls"] == "Order" and o not in w.objs)
    w2.objs[oid] = w2.objs.pop(new)
    w2.links = {(i, oid if a == new else a, oid if b == new else b) for (i, a, b) in w2.links}
    return w2, notes


def explore(model, contracts, orders):
    cmap = {c.name: c for c in contracts}
    queue, seen, depth = [], {}, {}
    edges, disabled, notes_all = 0, [], []
    for methods in itertools.product(METHODS, repeat=orders):
        w = mv.World(model, copy.deepcopy(mv.SNAP0), mv.CLOCK0, 5)
        for oid, method in zip(ORDERS, methods):
            w, notes = place(w, cmap["placeOrder"], method, oid)
            notes_all += [("placeOrder", n) for n in notes]
        key = abstract(w)
        seen[key], depth[key] = w, orders
        queue.append(w)
    position = 0
    while position < len(queue):
        w = queue[position]
        position += 1
        key = abstract(w)
        for oid in ORDERS[:orders]:
            for name, args in calls_for(w, oid):
                failed, w2, notes = mv.step(w, cmap[name], args)
                if failed:
                    disabled.append((name, tuple(failed), depth[key]))
                    continue
                edges += 1
                notes_all += [(name, n) for n in notes]
                after = abstract(w2)
                if after not in seen:
                    seen[after], depth[after] = w2, depth[key] + 1
                    queue.append(w2)
    return seen, edges, disabled, notes_all


def second(first, other):
    """A snapshot with two orders: each is given by an abstract state."""
    def make(state, courier):
        status, method, _, done, payments = state
        return mv.order_snapshot(status, method, courier, "12:30" if done else None, payments, "12:45")

    a, b = make(first, first[2]), make(other, other[2])
    rename = {"o1": "o2", "oi1": "oi3", "oi2": "oi4", "dlv1": "dlv2", "pay1": "pay3", "pay2": "pay4"}
    for oid, obj in b["objects"].items():
        if oid in rename:
            obj = copy.deepcopy(obj)
            if oid == "o1":
                obj.update(number="O-0002", code={"value": "7300"})
            a["objects"][rename[oid]] = obj
    for link in b["links"]:
        new = [rename.get(link[0], link[0]), link[1], rename.get(link[2], link[2])]
        if new != link and new not in a["links"]:
            a["links"].append(new)
    return a


def timed(function):
    start = time.perf_counter()
    result = function()
    return result, time.perf_counter() - start


model, contracts, _ = mv.load()
(one, edges1, off1, notes1), seconds1 = timed(lambda: explore(model, contracts, 1))
(two, edges2, off2, notes2), seconds2 = timed(lambda: explore(model, contracts, 2))
print("===== Reachability")
for n, seen, edges, off, notes, seconds in ((1, one, edges1, off1, notes1, seconds1),
                                            (2, two, edges2, off2, notes2, seconds2)):
    print(f"orders {n}: states {len(seen)}, enabled calls {edges}, disabled {len(off)}, "
          f"findings {len(notes)}, time {seconds:.2f} s")
for n, off in ((1, off1), (2, off2)):
    only = sum(op == "acceptAssignment" and failed == ("R3_free",) for op, failed, _ in off)
    print(f"orders {n}: refusals of acceptAssignment where ONLY R3_free is false: {only}")


def refusals(off):
    return {(op, failed[0]) for op, failed, _ in off if len(failed) == 1}


print(f"\"operation, precondition\" pairs with a refusal test: 1 order — {len(refusals(off1))}, "
      f"2 orders — {len(refusals(off2))}; new: {sorted(refusals(off2) - refusals(off1))}")

print("===== Space of pairs")
singles = sorted({s[0] for s in one}, key=str)
(valid, total), seconds3 = timed(lambda: (
    {(a, b) for a, b in itertools.product(singles, repeat=2) if not mv.violations(model, second(a, b))},
    len(singles) ** 2))
print(f"pairs of {len(singles)} reachable single states: {total}; valid {len(valid)}; time {seconds3:.2f} s")
reach = set(two)
print(f"reachable pairs {len(reach)}; common {len(reach & valid)}; reachable but invalid {len(reach - valid)}; "
      f"valid but unreachable {len(valid - reach)}")
for pair in sorted(valid - reach, key=str)[:10]:
    print("   unreachable:", pair)
for pair in sorted(reach - valid, key=str)[:5]:
    print("   invalid:", pair, mv.violations(model, second(*pair)))
busy = [(a, b) for a, b in itertools.product(singles, repeat=2)
        if a[2] and a[2] == b[2] and not a[3] and not b[3]]
print(f"pairs \"both deliveries active with the same courier\": {len(busy)}; of them valid "
      f"{sum(p in valid for p in busy)}, reachable {sum(p in reach for p in busy)}")

print("===== Mutant \"duplicate number\"")
text = Path(mv.CT).read_text(encoding="utf-8")
old = "set o.number := newNumber()"
assert text.count(old) == 1
mutant = Path(tempfile.mkdtemp()) / "mutant.ct"
mutant.write_text(text.replace(old, "set o.number := 'O-0001'"), encoding="utf-8")
book = mv.CT
mv.CT = mutant
model_m, contracts_m, _ = mv.load()
mv.CT = book
for n in (1, 2):
    (_, _, _, notes), seconds = timed(lambda: explore(model_m, contracts_m, n))
    kinds = sorted({note.split(" violated")[0] for _, note in notes})
    print(f"orders {n}: findings {len(notes)} {kinds or '— mutant NOT detected'}; time {seconds:.2f} s")

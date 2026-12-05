"""Section 7.3. Validation of the analysis model: snapshot space, reachability by contracts, check generation.

  python -I chapters/ch07/code/p73/model_validate.py space   [--json out.json]
  python -I chapters/ch07/code/p73/model_validate.py explore [--json out.json]
  python -I chapters/ch07/code/p73/model_validate.py gen     <out_dir>

space   — generates snapshots of the “Order” aggregate in a bounded space (status × payment method × courier ×
          actual time × payments × planned time) and point perturbations of the base snapshot. For every snapshot
          the violated invariants and multiplicities are computed. Hence consistency (witnesses — valid snapshots
          for every status) and independence (for every invariant a snapshot violating only it).
explore — breadth-first search of the states reachable from the initial snapshot by calls of system operations
          according to the contracts (preconditions, effect, postconditions, invariants, frame). The abstract state
          is (status, method, courier, actual time, payments). It is compared with the valid states of the space
          and with the transitions of the state machine.
gen     — generation of checks (see gen_checks.py): Gherkin scenarios for every reachable transition, refusal
          tests for every disabled call with the name of the false precondition, negative snapshots.
Model, constraints and contracts are the final versions of section 7.2 (ch07/code/p72).
"""
import collections
import copy
import datetime as dt
import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
from model_evolution import parse_domain, parse_sm  # noqa: E402
from ocl_mini import Evaluator, OclError, Ref  # noqa: E402
from ssd_check import (Model, World, check_invariants, check_multiplicities, frame_violations,  # noqa: E402
                       load_ocl, parse_contracts, run_effect)

P72 = ROOT / "chapters/ch07/code/p72"
P73 = Path(__file__).resolve().parent
VERSIONS = {"v6": (P72 / "delivery_v6.ocl", P72 / "contracts_v5.ct"), "v7": (P73 / "delivery_v7.ocl", P73 / "contracts_v6.ct")}
DOMAIN = P72 / "domain_v6.puml"
OCL, CT = VERSIONS["v6"]
SM = ROOT / "chapters/ch05/code/p54/order_states_v5.puml"
SNAP0 = json.loads((P72 / "snapshot_typed.json").read_text(encoding="utf-8"))
STATUSES = ["created", "paid", "preparing", "ready", "handedToCourier", "delivered", "cancelled"]
CLOCK0 = "2026-11-28T12:00"


def load():
    dom = parse_domain(str(DOMAIN))
    roles, contracts, _ = parse_contracts(str(CT))
    model = Model(dom, roles)
    load_ocl(str(OCL), model)
    return model, contracts, parse_sm(str(SM))


def money(x, cur="UAH"):
    return {"total": x, "currency": cur}


def t(s):
    return {"value": f"2026-11-28T{s}"}


PAYMENTS = {  # payment patterns of an order of 225 UAH
    "none": [],
    "payment": [("payment", 225, "UAH")],
    "partial": [("payment", 100, "UAH")],
    "payment+refund": [("payment", 225, "UAH"), ("refund", 225, "UAH")],
    "payment EUR": [("payment", 225, "EUR")],
    "refund only": [("refund", 225, "UAH")],
}


def order_snapshot(status, method, courier, actual, payments, planned, extra=None):
    """Snapshot: catalogue and couriers of the initial snapshot + one order with two items (225 UAH)."""
    s = copy.deepcopy(SNAP0)
    o, links = s["objects"], s["links"]
    o["o1"] = {"class": "Order", "code": {"value": "6200"}, "number": "O-0001", "createdAt": t("12:00"),
               "paymentMethod": method, "status": status}
    o["oi1"] = {"class": "OrderItem", "qty": 1, "price": money(180)}
    o["oi2"] = {"class": "OrderItem", "qty": 1, "price": money(45)}
    o["dlv1"] = {"class": "Delivery", "address": {"city": "Kyiv", "street": "Sichovykh Striltsiv", "building": "21"},
                 "plannedTime": t(planned)}
    if actual:
        o["dlv1"]["actualTime"] = t(actual)
    links += [["o1", "customer", "c1"], ["o1", "merchant", "pr1"], ["o1", "items", "oi1"], ["o1", "items", "oi2"],
              ["oi1", "product", "prod1"], ["oi2", "product", "prod2"], ["o1", "delivery", "dlv1"]]
    if courier:
        links.append(["dlv1", "courier", courier])
    for i, (kind, amount, cur) in enumerate(PAYMENTS[payments], 1):
        o[f"pay{i}"] = {"class": "Payment", "kind": kind, "amount": money(amount, cur), "time": t("12:10")}
        links.append(["o1", "payments", f"pay{i}"])
    if extra:
        extra(o, links)
    return s


def violations(model, snap):
    w = World(model, snap, CLOCK0, 5)
    out = set()
    for x in check_invariants(w):
        out.add(x.split(" ")[0])
    for x in check_multiplicities(w):
        out.add("multiplicity")
    return out


# ------------------------------------------------------------------------------------------- space
DIMS = {"status": STATUSES, "method": ["card", "cash"], "courier": [None, "cr1"],
        "actualTime": [None, "13:30", "11:00"], "payments": list(PAYMENTS), "plannedTime": ["12:45", "11:30"]}


def second_order(number, code):
    def f(o, links):
        o["o2"] = {"class": "Order", "code": {"value": code}, "number": number, "createdAt": t("12:05"),
                   "paymentMethod": "cash", "status": "created"}
        o["oi3"] = {"class": "OrderItem", "qty": 1, "price": money(420)}
        o["dlv2"] = {"class": "Delivery", "address": {"city": "Kyiv", "street": "Khreshchatyk", "building": "1"},
                     "plannedTime": t("12:50")}
        links += [["o2", "customer", "c1"], ["o2", "merchant", "pr2"], ["o2", "items", "oi3"],
                  ["oi3", "product", "prod3"], ["o2", "delivery", "dlv2"]]
    return f


def busy_courier(o, links):
    o["dlv9"] = {"class": "Delivery", "address": {"city": "Kyiv", "street": "Other", "building": "2"},
                 "plannedTime": t("12:50")}
    o["o9"] = {"class": "Order", "code": {"value": "7100"}, "number": "O-0009", "createdAt": t("12:01"),
               "paymentMethod": "cash", "status": "preparing"}
    o["oi9"] = {"class": "OrderItem", "qty": 1, "price": money(420)}
    links += [["o9", "customer", "c1"], ["o9", "merchant", "pr2"], ["o9", "items", "oi9"], ["oi9", "product", "prod3"],
              ["o9", "delivery", "dlv9"], ["dlv9", "courier", "cr1"]]


def set_attr(oid, attr, val):
    def f(o, links):
        o[oid][attr] = val
    return f


def drop_items(o, links):
    links[:] = [ln for ln in links if not (ln[0] == "o1" and ln[1] == "items")]
    for k in ("oi1", "oi2"):
        o.pop(k)
    links[:] = [ln for ln in links if ln[0] not in ("oi1", "oi2")]


def both(*fs):
    def f(o, links):
        for g in fs:
            g(o, links)
    return f


def drop_delivery(o, links):
    links[:] = [ln for ln in links if not (ln[0] == "o1" and ln[1] == "delivery")]
    o.pop("dlv1")
    links[:] = [ln for ln in links if ln[0] != "dlv1"]


BASE = dict(status="preparing", method="cash", courier="cr1", actualTime=None, payments="none",
            plannedTime="12:45")
PAID = dict(status="paid", method="card", courier=None, actualTime=None, payments="payment", plannedTime="12:45")
PERTURB = {  # point perturbations of a valid base snapshot (status “preparing”, cash, courier cr1)
    "no items": drop_items,
    "no delivery": drop_delivery,
    "quantity 0 (second item), first ×2": both(set_attr("oi1", "qty", 2), set_attr("oi2", "qty", 0)),
    "price −1 (second item), first ×2": both(set_attr("oi1", "qty", 2), set_attr("oi2", "price", money(-1))),
    "payment dated 11:00 (paid order)": (PAID, set_attr("pay1", "time", t("11:00"))),
    "price 10 (total < minimum)": lambda o, ln: (o["oi1"].update(price=money(10)), o["oi2"].update(price=money(5))),
    "item price in EUR": set_attr("oi2", "price", money(45, "EUR")),
    "code \"62a0\"": set_attr("o1", "code", {"value": "62a0"}),
    "second order with the same number": second_order("O-0001", "7300"),
    "second order with the same code": second_order("O-0002", "6200"),
    "the courier has another unfinished delivery": busy_courier,
}


def cmd_space(js):
    model, _, _ = load()
    rows = []
    for combo in itertools.product(*DIMS.values()):
        p = dict(zip(DIMS, combo))
        v = violations(model, order_snapshot(p["status"], p["method"], p["courier"], p["actualTime"],
                                             p["payments"], p["plannedTime"]))
        rows.append({**p, "violated": sorted(v)})
    base = BASE
    pert = []
    for name, f in PERTURB.items():
        b, f = f if isinstance(f, tuple) else (base, f)
        v = violations(model, order_snapshot(*b.values(), extra=f))
        pert.append({"perturbations": name, "violated": sorted(v)})
    invs = [n for _, n, _, _ in model.invs] + ["multiplicity"]
    valid = [r for r in rows if not r["violated"]]
    print(f"Space: {len(rows)} snapshots ({' × '.join(str(len(v)) for v in DIMS.values())}); "
          f"valid {len(valid)} ({100 * len(valid) / len(rows):.1f} %)")
    print("\nConsistency — valid snapshots by status (count; witness):")
    for s in STATUSES:
        vs = [r for r in valid if r["status"] == s]
        ex = vs[0] if vs else None
        print(f"  {s:16} {len(vs):4}" + (f"   witness: {ex['method']}, courier {ex['courier'] or '—'}, "
                                         f"actTime {ex['actualTime'] or '—'}, payments \"{ex['payments']}\"" if ex else
                                         "   NO WITNESS"))
    print("\nIndependence — snapshots violating only this invariant (space + perturbations):")
    alone = collections.Counter()
    for r in rows + pert:
        if len(r["violated"]) == 1:
            alone[r["violated"][0]] += 1
    viol_any = collections.Counter(x for r in rows + pert for x in r["violated"])
    for n in invs:
        print(f"  {n:34} violate {viol_any[n]:4}; only it {alone[n]:4}"
              + ("" if alone[n] else ("   ← never violated" if not viol_any[n] else "   ← NOT INDEPENDENT in the space")))
    print("\nPoint perturbations of the base snapshot:")
    for r in pert:
        print(f"  {r['perturbations']:42} → {', '.join(r['violated']) or 'nothing violated'}")
    if js:
        Path(js).write_text(json.dumps({"space": rows, "perturbations": pert, "invariants": invs}, ensure_ascii=False,
                                       indent=0), encoding="utf-8")


# ------------------------------------------------------------------------------------------- explore
def abstract(w, oid="o1"):
    if oid not in w.objs:
        return None
    a = w.objs[oid]["attrs"]
    r = Ref(oid)
    d = w.nav(r, "delivery", False)
    pays = sorted(((w.objs[p.oid]["attrs"]["kind"], w.objs[p.oid]["attrs"]["amount"]["total"]) for p in w.nav(r, "payments", False)))
    pat = {(): "none", (("payment", 225),): "payment", (("payment", 225), ("refund", 225)): "payment+refund"}
    return (a.get("status"), a.get("paymentMethod"), "cr" if d and w.nav(d, "courier", False) else None,
            "yes" if d and w.objs[d.oid]["attrs"].get("actualTime") else None, pat.get(tuple(pays), str(pays)))


def calls(w):
    """Candidate calls for order o1 (arguments come from the current state)."""
    z = Ref("o1")
    code = w.objs["o1"]["attrs"]["code"]["value"]
    out = [("payOrder", {"order": z}), ("paymentConfirmed", {"order": z, "amount": 225}),
           ("paymentConfirmed", {"order": z, "amount": 100}),
           ("confirmDelivery", {"order": z, "code": "0000"}),
           ("paymentDeclined", {"order": z, "reason": "bank refusal"}),
           ("paymentDeclined", {"order": z, "reason": ""}),
           ("cancelByOperator", {"order": z, "reason": ""}),
           ("cancelUnpaid", {"order": z}), ("acceptOrder", {"order": z}),
           ("markReady", {"order": z}), ("confirmDelivery", {"order": z, "code": code}),
           ("cancelOrder", {"order": z}), ("cancelByOperator", {"order": z, "reason": "stop list"})]
    for k in ("cr1", "cr2"):
        out += [("acceptAssignment", {"order": z, "courier": Ref(k)}),
                ("rejectAssignment", {"order": z, "courier": Ref(k)}),
                ("pickUpOrder", {"order": z, "courier": Ref(k), "code": code}),
                ("pickUpOrder", {"order": z, "courier": Ref(k), "code": "0000"})]
    return out


def step(w, c, args):
    """Performs a call: (false preconditions, new world, findings)."""
    ev = Evaluator(w)
    env = dict(args)
    failed = [pn for pn, ast, _, _ in c.pre if not ev.ev(ast, env)]
    if failed:
        return failed, None, []
    w2 = w.snapshot()
    w2.pre = w2.snapshot()
    w2.new = set()
    notes = []
    try:
        run_effect(w2, c.effect, env, [])
    except OclError as e:
        return [], None, [f"effect: {e}"]
    for pn in list(args):
        env[pn + "@pre"] = env[pn]
    ev2 = Evaluator(w2)
    notes += [f"postcondition {pn}" for pn, ast, _, _ in c.post if not ev2.ev(ast, env)]
    notes += check_invariants(w2) + check_multiplicities(w2)
    if c.changes and c.changes != "none":
        notes += [f"frame: {x}" for x in frame_violations(w2, {s.strip() for s in c.changes.split(",")})]
    elif c.changes == "none" and (w2.objs != w2.pre.objs or w2.links != w2.pre.links):
        notes.append("changes: none — but the state changed")
    w2.pre = None
    w2.clock += dt.timedelta(minutes=5)
    return [], w2, notes


def explore(model, contracts):
    cmap = {c.name: c for c in contracts}
    roots = []
    for method in ("card", "cash", "wallet"):
        w = World(model, copy.deepcopy(SNAP0), CLOCK0, 5)
        c = cmap["placeOrder"]
        args = {"customer": Ref("c1"), "merchant": Ref("pr1"), "items": [{"product": Ref("prod1"), "qty": 1},
                {"product": Ref("prod2"), "qty": 1}], "address": {"city": "Kyiv", "street": "Sichovykh Striltsiv",
                                                                    "building": "21"}, "paymentMethod": method}
        _, w2, notes = step(w, c, args)
        oid = next(o for o in w2.objs if w2.objs[o]["cls"] == "Order")
        if oid != "o1":                       # rename for uniformity
            w2.objs["o1"] = w2.objs.pop(oid)
            w2.links = {(i, "o1" if a == oid else a, "o1" if b == oid else b) for (i, a, b) in w2.links}
        roots.append((w2, [("placeOrder", {"paymentMethod": method})]))
    seen, queue, edges, disabled, notes_all = {}, [], [], [], []
    paths = {}
    for w, pth in roots:
        k = abstract(w)
        if k not in seen:
            seen[k] = w
            paths[k] = pth
            queue.append(w)
    while queue:
        w = queue.pop(0)
        k = abstract(w)
        for name, args in calls(w):
            failed, w2, notes = step(w, cmap[name], args)
            argtxt = ", ".join(f"{a}={v.oid if isinstance(v, Ref) else v}" for a, v in args.items() if a != "order")
            ser = {a: ("@" + v.oid if isinstance(v, Ref) else v) for a, v in args.items()}
            if failed:
                disabled.append({"state": k, "operation": name, "arguments": argtxt, "false": failed,
                                 "path": paths[k], "call": [name, ser]})
                continue
            k2 = abstract(w2)
            edges.append({"from": k, "operation": name, "arguments": argtxt, "to": k2, "findings": notes,
                          "path": paths[k], "call": [name, ser]})
            notes_all += notes
            if k2 not in seen:
                seen[k2] = w2
                paths[k2] = paths[k] + [(name, ser)]
                queue.append(w2)
    return seen, edges, disabled, notes_all


def deser(args):
    return {a: (Ref(v[1:]) if isinstance(v, str) and v.startswith("@") else v) for a, v in args.items()}


def replay(model, contracts, path):
    """Reproduces a state by the path of calls from the initial snapshot (for the generated tests)."""
    cmap = {c.name: c for c in contracts}
    w = World(model, copy.deepcopy(SNAP0), CLOCK0, 5)
    for i, (name, args) in enumerate(path):
        if i == 0:
            args = {"customer": "@c1", "merchant": "@pr1", "items": [{"product": Ref("prod1"), "qty": 1},
                    {"product": Ref("prod2"), "qty": 1}], "address": {"city": "Kyiv", "street": "Sichovykh Striltsiv",
                                                                        "building": "21"}, **args}
        failed, w2, notes = step(w, cmap[name], deser(args))
        if failed or notes:
            raise AssertionError(f"step {i + 1} {name}: {failed or notes}")
        if i == 0:
            oid = next(o for o in w2.objs if w2.objs[o]["cls"] == "Order")
            if oid != "o1":
                w2.objs["o1"] = w2.objs.pop(oid)
                w2.links = {(j, "o1" if a == oid else a, "o1" if b == oid else b) for (j, a, b) in w2.links}
        w = w2
    return w


def cmd_explore(js):
    model, contracts, sm = load()
    seen, edges, disabled, notes = explore(model, contracts)
    print(f"Reachable abstract states: {len(seen)}; transitions (enabled calls): {len(edges)}; "
          f"disabled calls: {len(disabled)}; findings during execution: {len(notes)}")
    by_status = collections.Counter(k[0] for k in seen)
    print("States by status: " + ", ".join(f"{s} {by_status[s]}" for s in STATUSES))
    ops_used = collections.Counter(e["operation"] for e in edges)
    print("Enabled operations: " + ", ".join(f"{o} {n}" for o, n in sorted(ops_used.items())))
    never = sorted({c.name for c in contracts} - set(ops_used) - {"placeOrder"})
    print("Never enabled: " + (", ".join(never) or "none"))
    # transitions of the state machine
    moves = {(e["from"][0], e["to"][0]) for e in edges if e["from"][0] != e["to"][0]} | {("[*]", "created")}
    sm_moves = {(x["src"], x["dst"]) for x in sm["transitions"]}
    print(f"\nTransitions of the state machine: {len(sm_moves)}; covered by reachable calls: {len(sm_moves & moves)}")
    for s, d in sorted(sm_moves - moves):
        print(f"  not covered: {s} → {d}")
    for s, d in sorted(moves - sm_moves):
        print(f"  outside the machine: {s} → {d}")
    # precondition coverage
    only = collections.Counter((d["operation"], d["false"][0]) for d in disabled if len(d["false"]) == 1)
    anyf = collections.Counter((d["operation"], p) for d in disabled for p in d["false"])
    print("\nPrecondition coverage (false in a reachable state: total / as the only reason of refusal):")
    for c in contracts:
        if c.name == "placeOrder":
            continue
        for pn, *_ in c.pre:
            k = (c.name, pn)
            print(f"  {c.name}.{pn}: {anyf.get(k, 0)} / {only.get(k, 0)}"
                  + ("   ← never the only reason" if not only.get(k) else ""))
    # enabled calls that do not change the status (candidates for weak preconditions)
    idle = collections.Counter((e["operation"], e["from"][0]) for e in edges if e["from"] == e["to"])
    print("\nEnabled calls that do not change the abstract state (operation, status: count):")
    for (o, st), n in sorted(idle.items()):
        print(f"  {o:22} {st:16} {n}")
    # comparison with the space of valid snapshots
    sp = Path(__file__).with_name(f"space_{'v7' if OCL == VERSIONS['v7'][0] else 'v6'}.json")
    if sp.exists():
        rows = json.loads(sp.read_text(encoding="utf-8"))["space"]
        valid = {(r["status"], r["method"], "cr" if r["courier"] else None, "yes" if r["actualTime"] else None,
                  r["payments"]) for r in rows if not r["violated"] and r["plannedTime"] == "12:45"}
        reach = {(k[0], "card" if k[1] == "wallet" else k[1], k[2], k[3], k[4]) for k in seen}
        print(f"\nValid snapshots of the space: {len(valid)}; reachable states (wallet ≡ card): {len(reach)}; "
              f"common: {len(valid & reach)}")
        print("Reachable but invalid: " + (", ".join(map(str, sorted(reach - valid, key=str))) or "none"))
        print("Valid but unreachable:")
        for k in sorted(valid - reach, key=lambda k: (STATUSES.index(k[0]), str(k))):
            print(f"  {k}")
    if js:
        Path(js).write_text(json.dumps({"states": [list(k) for k in seen], "transitions": edges, "disabled": disabled,
                                        "findings": notes}, ensure_ascii=False, indent=0, default=str),
                            encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1]
    if "--ver" in sys.argv:
        OCL, CT = VERSIONS[sys.argv[sys.argv.index("--ver") + 1]]
    js = sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None
    {"space": cmd_space, "explore": cmd_explore}[cmd](js)

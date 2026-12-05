"""Exercises 3.3-2 and 3.3-3. Conformance of the code v2/order.py to the model order_states.puml.

  python solutions/ch03/3.3/conformance_v2.py

1) Pipeline check: transitions (including those without triggers) and deferred events of model and code.
2) Behaviour: all 30 cells of the state × event matrix (listing 3.15).
3) Trace of scenario S4 distinguishing commands from signals.
"""
import ast
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE / "v2"))
import sm_exec  # noqa: E402
from model_ci import code_transitions, puml_transitions  # noqa: E402
import order as code  # noqa: E402

MODEL = HERE / "v2/models/order_states.puml"
CODE = HERE / "v2/order.py"


def model_deferred(path):
    return {(m.group(1), m.group(2)) for m in
            re.finditer(r"^\s*state\s+(\S+)\s*:\s*defer\s*/\s*(\S+)", path.read_text(encoding="utf-8"), re.M)}


def code_deferred(path, table="DEFERRED"):
    values = {}
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            values.update({s.targets[0].id: s.value.value for s in node.body
                           if isinstance(s, ast.Assign) and isinstance(s.value, ast.Constant)})
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == table:
            return {(values[k.attr], e.value) for k, v in zip(node.value.keys, node.value.values) for e in v.elts}
    return set()


def pipeline(model_path):
    problems = []
    m, c = puml_transitions(model_path), code_transitions(CODE, "TRANSITIONS")
    problems += [f"transition only in code:  {s} --{e or '⟨completion⟩'}--> {t}" for s, e, t in sorted(c - m)]
    problems += [f"transition only in model: {s} --{e or '⟨completion⟩'}--> {t}" for s, e, t in sorted(m - c)]
    md, cd = model_deferred(model_path), code_deferred(CODE)
    problems += [f"defer only in code:  {s}: {e}" for s, e in sorted(cd - md)]
    problems += [f"defer only in model: {s}: {e}" for s, e in sorted(md - cd)]
    return len(m), len(md), problems


def model_cell(trans, behav, state, event):
    log = []
    m = sm_exec.Machine(trans, behav, lambda t, s: log.append(s))
    m.state = state
    m.put(1, event)
    m.step()
    if any("DEFERRED" in x for x in log):
        return "deferred", state
    if any("DISCARDED" in x for x in log):
        return "discarded", state
    return "transition", m.state


def code_cell(state, event):
    o = code.Order("O")
    o.status = code.S(state)
    try:
        o.handle(event)
    except code.CommandRejected:
        pass
    _ev, kind, new = o.log[0]
    return kind, new


def trace_model(trans, behav, external):
    result = []

    def log(t, s):
        x = re.search(r"RTC step: event «(.+?)»: \S+ → (\S+)", s)
        if x:
            result.append((x.group(1), "transition", x.group(2)))
        x = re.search(r"RTC step: completion event of state (\S+) → (\S+)", s)
        if x and x.group(2) != "[*]":
            result.append(("", "transition", x.group(2)))
        x = re.search(r"event «(.+?)» in state ([^:]+):.*?(DEFERRED|DISCARDED)", s)
        if x:
            result.append((x.group(1), "deferred" if x.group(3) == "DEFERRED" else "discarded", x.group(2)))

    machine = sm_exec.Machine(trans, behav, log)

    def finished(t, s):
        x = re.search(r"event «(.+?)» discarded: machine terminated", s)
        if x:
            result.append((x.group(1), "discarded", machine.timeline[-2][1]))
        else:
            log(t, s)

    machine.log = finished
    machine.run(external)
    return result


def trace_code(external, cooking_done_at):
    """External events in time order; cooking completes at cooking_done_at."""
    o = code.Order("O-5")
    replies = []
    for _t, event in sorted(external + [(cooking_done_at, code.COMPLETION)]):
        if event == code.COMPLETION and o.status != code.S.PREPARING:
            continue   # cooking was interrupted by leaving the state: there will be no completion event
        try:
            o.handle(event)
        except code.CommandRejected as e:
            replies.append(str(e))
    return o.log, replies


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    print("== 1. Pipeline check model ↔ code")
    n, d, problems = pipeline(MODEL)
    print(f"   transitions (including the one without a trigger): {n}; deferred events: {d}; discrepancies: {len(problems)}")
    for p in problems:
        print("   " + p)
    text = MODEL.read_text(encoding="utf-8")
    for label, old, new in (("defer removed", "state preparing : defer / courierPickedUp\n", ""),
                            ("transition without a trigger removed", "preparing --> ready\n", "")):
        f = Path(tempfile.mkdtemp()) / "_mutant.puml"
        f.write_text(text.replace(old, new), encoding="utf-8")
        found = pipeline(f)[2]
        print(f"   negative check «{label}»: " + ("; ".join(found) or "NOT DETECTED"))
        f.unlink()

    print("== 2. State × event matrix: model and code")
    trans, behav = sm_exec.load(MODEL)
    states = ["created", "paid", "preparing", "ready", "handedToCourier"]
    events = sorted({t["trigger"] for t in trans if t["trigger"] and t["src"] != "[*]"})
    same, diffs = 0, []
    for s in states:
        for e in events:
            mk, ms = model_cell(trans, behav, s, e)
            ck, cs = code_cell(s, e)
            normal = "discarded" if ck == "rejected" else ck
            if (mk, ms) == (normal, cs):
                same += 1
            else:
                diffs.append(f"{s} × {e}: model {mk} {ms}; code {ck} {cs}")
    rejected = [(s, e) for s in states for e in events if code_cell(s, e)[0] == "rejected"]
    print(f"   cells {len(states) * len(events)}: same state and way of handling — {same}; different — {len(diffs)}")
    for x in diffs:
        print("   " + x)
    print(f"   of those discarded in the model, the code rejects as commands with a reply to the client: {len(rejected)}")

    c4 = [(5, "paymentConfirmed"), (6, "merchantAccepted"), (20, "courierPickedUp"), (25, "cancel"),
          (40, "confirmDelivery")]
    late = [(5, "paymentConfirmed"), (6, "merchantAccepted"), (28, "courierPickedUp"), (30, "cancel"),
            (40, "confirmDelivery")]
    for title, external in (("== 3a. Scenario S4 with the book's times (cooking lasts from minute 6 to 26)", c4),
                            ("== 3b. S4: the courier picks up after readiness, cancellation when already on the way", late)):
        print(title)
        tm = trace_model(trans, behav, external)
        tc, replies = trace_code(external, cooking_done_at=26)
        print(f"   {'model':<58}code")
        show = lambda r: f"{r[0] or '⟨completion⟩'} | {r[1]} | {r[2]}" if r else "—"
        for i in range(max(len(tm), len(tc))):
            print(f"   {show(tm[i] if i < len(tm) else None):<58}{show(tc[i] if i < len(tc) else None)}")
        norm = [(e, "discarded" if k == "rejected" else k, st) for e, k, st in tc]
        print(f"   traces match (a rejection counts as a discard): {norm == tm}")
        print("   replies to the client: " + ("; ".join(replies) or "none"))


if __name__ == "__main__":
    main()

"""Exercises 6.4-3 and 6.4-4. An action oracle for the state machine, new mutants K4 and K5, a new mutation score.

  python solutions/ch06/6.4/mutants_ext.py   (a few minutes)

The old oracles are the functions of chapters/ch06/code/p64/mutate_behavior.py unchanged. The new ones:
  AD11    — ad11.py (exercise 1);
  SQ11n   — the negative scenarios of negative.py (exercise 2);
  ACTIONS — the sequences of action names at each external step of the 9 scenarios compared with v5; a mutant is
            detected if the set of differences changed relative to the set given by the reference v6.
"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for p in (ROOT / "tools", ROOT / "chapters/ch06/code/p64", HERE):
    sys.path.insert(0, str(p))
import ad11  # noqa: E402
import hsm as hsm  # noqa: E402
import mutate_behavior as mb  # noqa: E402
import negative  # noqa: E402
from model_evolution import parse_domain  # noqa: E402

V5 = ROOT / "chapters/ch05/code/p54/order_states_v5.puml"
V6 = mb.P63 / "order_states_v6.puml"
STATUSES = set(parse_domain(mb.P62 / "domain_v5.puml")["enums"]["OrderStatus"])
SCENARIOS = sorted(mb.P63.glob("w*.json"))


def action_trace(path, scenario):
    run = hsm.run_scenario(hsm.Machine(path), json.loads(scenario.read_text(encoding="utf-8")), STATUSES)
    return [(e["event"], tuple(a.split("/", 1)[1] for a in e["actions"] if "/" in a and not a.startswith("aborted")))
            for e in run.events_log if e["source"] == "pool"]


def action_oracle(path):
    found = set()
    for scenario in SCENARIOS:
        for i, (a, b) in enumerate(zip(action_trace(V5, scenario), action_trace(path, scenario))):
            if a[1] != b[1]:
                found.add((scenario.stem, i, a[1], b[1]))
    return found


def replace(old, new):
    return lambda t: t.replace(old, new, 1)


NEW_ACT = [
    ("D11", "K4", "action \"Mark ready\" assigned to the courier lane",
     lambda t: t.replace("a4, o3, f1, a5, a6, o4", "a4, o3, f1, a5, o4").replace("a9, o5,", "a6, a9, o5,")),
    ("D12", "K5", "the time-out stops acting during payment confirmation (a3 outside R1)",
     replace("region R1: a2, a3;", "region R1: a2;")),
]
NEW_SSD = [
    ("S11", "K4", "paymentConfirmed is sent by the customer, not the provider",
     ("ssd_uc2.puml", replace("P ->> S : paymentConfirmed", "C ->> S : paymentConfirmed"))),
    ("S12", "K5", "minimum amount boundary: \">\" instead of \">=\"",
     ("contracts_v2.ct", replace("->sum() >= merchant.minOrder", "->sum() > merchant.minOrder"))),
]
NEW_SM = [
    ("A11", "K4", "in \"paid\" the customer is notified instead of the merchant",
     replace("state paid : entry / notifyMerchant", "state paid : entry / notifyCustomer")),
    ("A12", "K5", "the repeated offer to the courier every 20 min instead of 2 min", replace("after(2 min)", "after(20 min)")),
]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    tmp = Path(tempfile.mkdtemp(prefix="p64x_"))
    scenarios = negative.write_scenarios()
    rows = []

    def row(mid, cat, desc, old, new):
        rows.append((mid, cat, desc, old, new))

    # activity
    base = mb.act_oracle(mb.P61 / "order_process_v2.act")[0]
    source = (mb.P61 / "order_process_v2.act").read_text(encoding="utf-8")
    for mid, cat, desc, f in mb.ACT + NEW_ACT:
        path = tmp / f"{mid}.act"
        text = f(source)
        assert text != source, mid
        path.write_text(text, encoding="utf-8")
        new = ad11.check(path)
        row(mid, cat, desc, mb.act_oracle(path)[0] != base,
            ("AD11" if any("warning" not in x for x in new) else "AD11 (warn.)") if new else "")
    # SSDs and contracts
    clean = negative.variant(tmp, "clean")
    base = mb.ssd_oracle(clean)[0]
    base_new = set(x.replace(str(clean), "") for x in negative.oracle(negative.variant(tmp, "clean_neg"), scenarios))
    for mid, cat, desc, (name, f) in mb.SSDM + NEW_SSD:
        folder = negative.variant(tmp, mid, f, name)
        old = mb.ssd_oracle(folder)[0] != base
        folder2 = negative.variant(tmp, mid + "_neg", f, name)
        errors = set(x.replace(str(folder2), "") for x in negative.oracle(folder2, scenarios))
        added = [x for x in errors - base_new if "n1_" in x or "n2_" in x]
        row(mid, cat, desc, old, "negative scenarios" if added else "")
    # state machine
    base = mb.hsm_oracle(V6)[0]
    base_actions = action_oracle(V6)
    source = V6.read_text(encoding="utf-8")
    for mid, cat, desc, f in mb.SM + NEW_SM:
        path = tmp / f"{mid}.puml"
        text = f(source)
        assert text != source, mid
        path.write_text(text, encoding="utf-8")
        row(mid, cat, desc, mb.hsm_oracle(path)[0] != base, "ACTIONS" if action_oracle(path) != base_actions else "")

    print(f"{'mutant':<6} {'cat.':<4} {'old':<6} {'new oracles':<20} description")
    for mid, cat, desc, old, new in rows:
        print(f"{mid:<6} {cat:<4} {'yes' if old else 'NO':<6} {new or '—':<20} {desc}")
    added = {m[0] for m in NEW_ACT + NEW_SSD + NEW_SM}
    for label, subset in (("30 mutants of the book", [r for r in rows if r[0] not in added]),
                          ("6 new", [r for r in rows if r[0] in added]), ("all 36", rows)):
        n = len(subset)
        old = sum(r[3] for r in subset)
        strict = sum(r[3] or (bool(r[4]) and "warn" not in r[4]) for r in subset)
        print(f"{label}: old oracles {old}/{n} = {old / n:.0%}; together with the new ones {strict}/{n} = {strict / n:.0%} "
              "(AD11 warnings not counted)")
    sm = [r for r in rows if r[0].startswith("A")]
    print(f"Action oracle on the state machine mutants: fired on {sum(r[4] == 'ACTIONS' for r in sm)} of {len(sm)}; "
          f"in addition to the old ones:  {[r[0] for r in sm if r[4] and not r[3]]}")
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()

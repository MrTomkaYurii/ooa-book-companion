"""Exercise 6.2-2. Two scenarios for uncovered transitions of machine v5 and a coverage table.

  python solutions/ch06/6.2/coverage_scenarios.py

New scenarios: s7 — the customer cancels an unpaid order (created → cancelled on "cancel");
s8 — the operator cancels a cash order in "ready". For s8 it is checked that the courier is released
and that no refund payment is created (the number of objects does not grow).
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P62 = ROOT / "chapters/ch06/code/p62"
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from model_evolution import parse_sm  # noqa: E402

load = lambda n: json.loads((P62 / n).read_text(encoding="utf-8"))
base = load("s6_operator.json")
segment = lambda sc, ssd: json.loads(json.dumps(next(s for s in sc["segments"] if s["ssd"] == ssd)))
order = segment(base, "ssd_uc1.puml")
step = lambda op, expect="success", **args: {"op": op, "args": args, "expected": expect}

s7 = {k: v for k, v in base.items() if k != "segments"}
s7["title"] = "UC5: the customer cancels an unpaid order"
s7["segments"] = [order, {"ssd": "ssd_uc5.puml", "steps": [step("cancelOrder", order="@o1")]}]

s8 = {k: v for k, v in base.items() if k != "segments"}
s8["title"] = "UC5 2b: the operator cancels a cash order in the ready state"
cash = segment(base, "ssd_uc1.puml")
cash["steps"][0]["args"]["paymentMethod"] = "PaymentMethod::cash"
whole = load("s2_cash.json")
accept = segment(whole, "ssd_uc3_6.puml")
ready = segment(whole, "ssd_uc7_8.puml")
ready["steps"] = [x for x in ready["steps"] if x["op"] == "markReady"]
s8["segments"] = [cash, accept, ready, {"ssd": "ssd_uc5.puml", "steps": [
    step("cancelOrder", "rejected: R1_customerMayCancel", order="@o1"),
    step("cancelByOperator", order="@o1", reason="the merchant cannot hand over the order")]}]
for name, sc in (("s7_cancel_unpaid.json", s7), ("s8_operator_ready_cash.json", s8)):
    sc["snapshot"] = "snapshot0.json"
    (HERE / name).write_text(json.dumps(sc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
(HERE / "snapshot0.json").write_text((P62 / "snapshot0.json").read_text(encoding="utf-8"), encoding="utf-8", newline="\n")

SSD = ["ssd_uc1.puml", "ssd_uc2.puml", "ssd_uc3_6.puml", "ssd_uc4.puml", "ssd_uc5.puml", "ssd_uc7_8.puml"]
OLD = [P62 / f"s{x}.json" for x in ("1_card", "2_cash", "3_minorder", "4_timeout", "5_cancel", "6_operator")]
NEW = [HERE / "s7_cancel_unpaid.json", HERE / "s8_operator_ready_cash.json"]
sm_path = ROOT / "chapters/ch05/code/p54/order_states_v5.puml"


def run(scenarios, out):
    args = [sys.executable, "-I", str(ROOT / "tools/ssd_check.py"), "--model", P62 / "domain_v5.puml", "--sm", sm_path,
            "--ocl", P62 / "delivery_v3.ocl", "--uc", ROOT / "chapters/ch04/code/p43/uc_v3_client.puml",
            ROOT / "chapters/ch04/code/p43/uc_v3_seller_courier.puml", "--specs",
            ROOT / "chapters/ch05/code/p54/uc_specs_v3.md", "--contracts", P62 / "contracts_v2.ct", "--ssd",
            *[P62 / s for s in SSD], "--scenario", *scenarios, "--json", out]
    r = subprocess.run([str(x) for x in args], capture_output=True, encoding="utf-8")
    if not Path(out).exists():
        sys.exit(r.stdout[-2000:] + r.stderr[-2000:])
    return r.stdout, json.loads(Path(out).read_text(encoding="utf-8"))


text, data = run(OLD + NEW, HERE / "_all.json")
(HERE / "ssd_check_all.out.txt").write_text(text.replace(str(ROOT), "."), encoding="utf-8", newline="\n")
print(text[text.index("Scenario s7"):].rstrip())
transitions = [(t["src"], t["dst"], t["event"], t["guard"]) for t in parse_sm(sm_path)["transitions"]
               if "[*]" not in (t["src"], t["dst"])]
pairs = sorted({(a, b) for a, b, _e, _g in transitions})
covered = {}
for title, scenarios in (("s1–s6", OLD), ("s1–s8", OLD + NEW)):
    out, _ = run(scenarios, HERE / "_part.json")
    got = set()
    for line in out.splitlines():
        cell = line.rsplit("|", 1)[-1].strip()
        if "→" in cell and "[*]" not in cell:
            got.add(tuple(cell.split("→")))
    covered[title] = got
for f in (HERE / "_all.json", HERE / "_part.json"):
    f.unlink()
print("\nCoverage of state pairs of machine v5 (without pseudostates):")
print(f"{'transition':<36}{'s1–s6':<8}s1–s8")
for a, b in pairs:
    print(f"{a + ' → ' + b:<36}" + "".join(f"{'yes' if (a, b) in covered[k] else '—':<8}" for k in covered))
print("total: " + "; ".join(f"{k} — {len(v & set(pairs))} of {len(pairs)}" for k, v in covered.items()))
print(f"transitions of the machine counting events and guards: {len(transitions)}, state pairs: {len(pairs)}")

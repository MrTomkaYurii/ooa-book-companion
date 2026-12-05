"""Exercise 6.4-1. Rule AD11: the lane of an action matches the initiator of the system operation.

  python solutions/ch06/6.4/ad11.py [model.act]

Action names on the diagram ("Confirm payment") do not coincide with operation names (paymentConfirmed),
so the link is set explicitly in trace.json: node label -> operation, "system" (the platform performs the action
itself) or "outside the system" (a physical action, the lane is not checked). The initiator of an operation is
taken from the contracts (the "actor" field), that is, from the same table 6.16, not from trace.json.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from activity_check import parse  # noqa: E402

TRACE = json.loads((HERE / "trace.json").read_text(encoding="utf-8"))
CONTRACTS = ROOT / "chapters/ch06/code/p62/contracts_v2.ct"
SYSTEM_LANE = "Platform"


def actors(path=CONTRACTS):
    out, op = {}, None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = re.match(r"operation\s+([^\s(]+)", line)
        if m:
            op = m.group(1)
        m = re.match(r"\s+actor:\s*(.+)", line)
        if m and op:
            name = m.group(1).strip()
            out[op] = SYSTEM_LANE if name.startswith("Timer") else name
    return out


def check(path):
    model, who, found = parse(path), actors(), []
    for nid in model["order"]:
        node = model["nodes"][nid]
        if node["kind"] not in ("action", "timeEvent", "signalEvent"):
            continue
        label, lane = node["label"], model["parts"].get(nid, "—")
        if label not in TRACE:
            found.append(f'[AD11] "{label}": no record of the corresponding operation (warning)')
            continue
        target = TRACE[label]
        if target == "outside the system":
            continue
        want = SYSTEM_LANE if target == "system" else who.get(target)
        if want is None:
            found.append(f'[AD11] "{label}": operation {target} is not in the contracts')
        elif lane != want:
            found.append(f'[AD11] "{label}": lane "{lane}", but the initiator of {target} is "{want}"')
    return found


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.path.insert(0, str(ROOT / "chapters/ch06/code/p64"))
    import mutate_behavior as mb

    source = ROOT / "chapters/ch06/code/p61/order_process_v2.act"
    if len(sys.argv) > 1:
        print("\n".join(check(sys.argv[1])) or "AD11: findings 0")
        sys.exit()
    print(f"Reference v2: AD11 findings {len(check(source))}")
    folder = HERE / "act_mutants"
    folder.mkdir(exist_ok=True)
    text = source.read_text(encoding="utf-8")
    for mid, cat, desc, mutate in mb.ACT:
        path = folder / f"{mid}.act"
        path.write_text(mutate(text), encoding="utf-8", newline="\n")
        found = check(path)
        if found:
            print(f"{mid} ({cat}, {desc}):")
            for item in found:
                print("   " + item)

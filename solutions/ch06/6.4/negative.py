"""Exercise 6.4-2. Negative scenarios for ssd_check.py and the mutants S3 and S7.

  python solutions/ch06/6.4/negative.py

Format extension: a scenario segment with the field "trace": "inadmissible" is not executed; it is only checked
that the listed sequence of operations is NOT in the set of traces of the SSD (a violation is SQ11n).
Ordinary segments are executed by tools/ssd_check.py unchanged; negative data are given by the existing
expectation "rejected: <precondition>".
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import ssd_check as ssd_check  # noqa: E402

P54, P62 = ROOT / "chapters/ch05/code/p54", ROOT / "chapters/ch06/code/p62"
SSD = ["ssd_uc1.puml", "ssd_uc2.puml", "ssd_uc3_6.puml", "ssd_uc7_8.puml", "ssd_uc4.puml", "ssd_uc5.puml"]
SCEN = ["s1_card.json", "s2_cash.json", "s3_minorder.json", "s4_timeout.json", "s5_cancel.json",
        "s6_operator.json"]


def trace_set(path):
    d = ssd_check.parse_ssd(path)
    return {t for t, _ in ssd_check.traces(d["root"], ssd_check.system_alias(d))}


def oracle(folder, extra=()):
    """Returns the list of errors: ordinary ssd_check findings and violations of negative traces SQ11n."""
    errors, scenarios = [], [folder / s for s in SCEN]
    for source in extra:
        data = json.loads(Path(source).read_text(encoding="utf-8"))
        positive = []
        for segment in data["segments"]:
            if segment.get("trace") != "inadmissible":
                positive.append(segment)
                continue
            ops = tuple(step["op"] for step in segment["steps"])
            if ops in trace_set(folder / segment["ssd"]):
                errors.append(f"SQ11n {Path(source).stem}: the trace {' → '.join(ops)} should have been inadmissible")
        if positive:
            target = folder / Path(source).name
            target.write_text(json.dumps(dict(data, segments=positive), ensure_ascii=False), encoding="utf-8")
            scenarios.append(target)
    args = [sys.executable, "-I", ROOT / "tools/ssd_check.py", "--model", folder / "domain_v5.puml",
            "--sm", P54 / "order_states_v5.puml", "--ocl", folder / "delivery_v3.ocl",
            "--uc", ROOT / "chapters/ch04/code/p43/uc_v3_client.puml",
            ROOT / "chapters/ch04/code/p43/uc_v3_seller_courier.puml", "--specs", P54 / "uc_specs_v3.md",
            "--contracts", folder / "contracts_v2.ct", "--ssd", *[folder / s for s in SSD],
            "--scenario", *scenarios]
    out = subprocess.run([str(a) for a in args], capture_output=True, encoding="utf-8").stdout
    errors += [x.strip() for x in out.split("Findings:")[-1].splitlines() if "error:" in x]
    return errors


# the corrected SSD of UC2: break stands BEFORE the successful payment, so it interrupts it
FIXED_BODY = """loop 3a: while the provider declines the payment
  C -> S : payOrder(order)
  P ->> S : paymentDeclined(order, reason)
  S --> C : declineReason
end
break *a: 15 min passed since createdAt without confirmation
  opt the payment was requested, no response
    C -> S : payOrder(order)
  end
  [->> S : cancelUnpaid(order)
  S --> C : cancellationNotice
end
C -> S : payOrder(order)
activate S
S ->> P : requestPayment(number, amount)
deactivate S
P ->> S : paymentConfirmed(order, amount)
S --> C : paymentConfirmation
"""


def fixed_ssd(text):
    start, end = text.index("loop "), text.index("note over")
    return text[:start] + FIXED_BODY + text[end:]


NEG_C3 = {"title": "no payment is possible after the time-out", "snapshot": "snapshot0.json", "segments": [
    {"ssd": "ssd_uc2.puml", "trace": "inadmissible",
     "steps": [{"op": o} for o in ("cancelUnpaid", "payOrder", "paymentConfirmed")]},
    {"ssd": "ssd_uc2.puml", "trace": "inadmissible",
     "steps": [{"op": o} for o in ("payOrder", "paymentConfirmed", "cancelUnpaid")]}]}


def negative_c7():
    data = json.loads((P62 / "s1_card.json").read_text(encoding="utf-8"))
    order_segment = data["segments"][0]
    steps = [{"op": "payOrder", "args": {"order": "@o1"}, "expected": "success"},
             {"op": "paymentConfirmed", "args": {"order": "@o1", "amount": 1},
              "expected": "rejected: R3_fullAmount"}]
    return {"title": "a partial payment must be rejected", "snapshot": "snapshot0.json",
            "clock": data.get("clock"), "step_min": data.get("step_min", 5),
            "segments": [order_segment, {"ssd": "ssd_uc2.puml", "steps": steps}]}


def write_scenarios():
    paths = []
    for name, data in (("n1_after_timeout.json", NEG_C3), ("n2_partial_payment.json", negative_c7())):
        path = HERE / name
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        paths.append(path)
    return paths


def variant(base, name, mutate=None, file=None, fix=False):
    folder = base / name
    shutil.copytree(P62, folder)
    if fix:
        target = folder / "ssd_uc2.puml"
        target.write_text(fixed_ssd(target.read_text(encoding="utf-8")), encoding="utf-8")
    if mutate:
        target = folder / file
        old = target.read_text(encoding="utf-8")
        new = mutate(old)
        assert new != old, name
        target.write_text(new, encoding="utf-8")
    return folder


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.path.insert(0, str(ROOT / "chapters/ch06/code/p64"))
    import mutate_behavior as mb

    mutants = {m[0]: m[3] for m in mb.SSDM}
    scenarios = write_scenarios()
    base = Path(tempfile.mkdtemp(prefix="neg_"))
    (HERE / "ssd_uc2_fixed.puml").write_text(fixed_ssd((P62 / "ssd_uc2.puml").read_text(encoding="utf-8")),
                                             encoding="utf-8", newline="\n")
    print("== 1. S3 on the SSD of the book: trace sets")
    original = trace_set(P62 / "ssd_uc2.puml")
    folder = variant(base, "c3", mutants["S3"][1], mutants["S3"][0])
    mutant = trace_set(folder / "ssd_uc2.puml")
    print(f"   reference {len(original)} traces, mutant {len(mutant)}; the sets coincide: {original == mutant}")
    for ops in (("cancelUnpaid", "payOrder"),
                ("payOrder", "paymentConfirmed", "cancelUnpaid")):
        print(f"   {' → '.join(ops)}: the reference {'admits it' if ops in original else 'does not admit it'}")
    fixed = trace_set(HERE / "ssd_uc2_fixed.puml")
    opt = lambda t: t.replace("break *a:", "opt *a:")
    folder = variant(base, "c3fixed", opt, "ssd_uc2.puml", fix=True)
    print("== 2. The corrected SSD: break before the successful payment")
    print(f"   reference {len(fixed)} traces, mutant break→opt {len(trace_set(folder / 'ssd_uc2.puml'))}; "
          f"coincide: {fixed == trace_set(folder / 'ssd_uc2.puml')}")
    print("== 3. Full run: the old scenarios and the old ones plus two negative ones")
    rows = (("book SSD", {}), ("book SSD + S3", {"mutate": mutants["S3"][1], "file": mutants["S3"][0]}),
            ("corrected", {"fix": True}), ("corrected + S3", {"fix": True, "mutate": opt, "file": "ssd_uc2.puml"}),
            ("corrected + S7", {"fix": True, "mutate": mutants["S7"][1], "file": mutants["S7"][0]}))
    for i, (label, kwargs) in enumerate(rows):
        old = oracle(variant(base, f"old{i}", **kwargs))
        new = oracle(variant(base, f"new{i}", **kwargs), scenarios)
        print(f"   {label:<18} errors: without negative {len(old)}, with negative {len(new)}")
        for item in new:
            print("      " + item.replace(str(base), "")[:170])
    shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    main()

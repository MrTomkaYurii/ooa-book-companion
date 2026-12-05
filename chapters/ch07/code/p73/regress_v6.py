"""Section 7.3. Tests generated from model v7 / contracts v6 run on the previous version (constraints v6, contracts v5).

  python -I chapters/ch07/code/p73/regress_v6.py
Shows which generated tests fail on the previous version, i.e. which behaviour changes validation introduced.
"""
import collections
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model_validate as mv  # noqa: E402

mv.OCL, mv.CT = mv.VERSIONS["v6"]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    model, contracts, _ = mv.load()
    cmap = {c.name: c for c in contracts}
    cases = json.loads((HERE / "generated/cases.json").read_text(encoding="utf-8"))["tests"]
    fails = collections.Counter()
    detail = []
    for c in cases:
        if c["kind"] == "violation":
            k = c["snapshot"]
            snap = (mv.order_snapshot(k["status"], k["method"], k["courier"], k["actualTime"], k["payments"],
                                      k["plannedTime"]) if "status" in k else None)
            if snap is None:
                pert = mv.PERTURB[k["perturbations"]]
                base, f = pert if isinstance(pert, tuple) else (mv.BASE, pert)
                snap = mv.order_snapshot(*base.values(), extra=f)
            got = sorted(mv.violations(model, snap))
            ok = got == [c["expected"]["violated"]]
            if not ok:
                fails["violation"] += 1
                detail.append(f"violation {c['expected']['violated']}: on v6 violated {got or 'nothing'}")
            continue
        w = mv.replay(model, contracts, c["path"])
        name, args = c["call"]
        failed, w2, notes = mv.step(w, cmap[name], mv.deser(args))
        if c["kind"] == "refusal":
            ok = failed == [c["expected"]["refusal"]]
        else:
            ok = not failed and not notes and list(mv.abstract(w2)) == c["expected"]["state"]
        if not ok:
            fails[c["kind"]] += 1
            detail.append(f"{c['kind']} {name} in state {c['from'][0]}: expected {c['expected']}, "
                          f"false on v6: {failed or '—'}")
    kinds = collections.Counter(c["kind"] for c in cases)
    print("Generated tests (v7) on the previous version of the model (constraints v6, contracts v5):")
    for k, n in kinds.items():
        print(f"  {k}: {n - fails[k]} of {n} pass, {fails[k]} fail")
    print("\nFailing tests:")
    for d in detail:
        print("  " + d)


if __name__ == "__main__":
    main()

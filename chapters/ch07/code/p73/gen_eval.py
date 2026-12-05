"""Section 7.3. How well the generated checks detect implementation defects.

  python -I chapters/ch07/code/p73/gen_eval.py [--json out.json]

The “implementation” is modelled by the effect of the contract. Effect mutants (operators DE, RV, ED of section
7.2) are applied to contracts v6; for every mutant the generated transition and refusal tests (generated/cases.json)
are run with two oracles:
  A — only the expected abstract state and refusal (what the Gherkin scenarios record);
  B — A plus assertions generated from contracts and constraints: postconditions, invariants, multiplicities, frame
      (run-time contract checking).
A mutant is detected if at least one test fails.
"""
import collections
import copy
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "p72"))
import model_validate as mv  # noqa: E402
from contract_strength import mutants  # noqa: E402
from ssd_check import World, parse_contracts  # noqa: E402

mv.OCL, mv.CT = mv.VERSIONS["v7"]


def run_cases(model, contracts, cases, strict):
    cmap = {c.name: c for c in contracts}
    for c in cases:
        try:
            w = World(model, copy.deepcopy(mv.SNAP0), mv.CLOCK0, 5)
            calls = c["path"] + [c["call"]]
            for i, (name, args) in enumerate(calls):
                last = i == len(calls) - 1
                if i == 0:
                    args = {"customer": "@c1", "merchant": "@pr1",
                            "items": [{"product": mv.Ref("prod1"), "qty": 1}, {"product": mv.Ref("prod2"), "qty": 1}],
                            "address": {"city": "Kyiv", "street": "Sichovykh Striltsiv", "building": "21"}, **args}
                if last and list(mv.abstract(w)) != c["from"]:
                    return False                  # the path led to a wrong state
                failed, w2, notes = mv.step(w, cmap[name], mv.deser(args))
                if last and c["kind"] == "refusal":
                    return_ok = failed == [c["expected"]["refusal"]]
                    if not return_ok:
                        return False
                    break
                if failed or w2 is None or (strict and notes):
                    return False
                if i == 0:
                    oid = next(o for o in w2.objs if w2.objs[o]["cls"] == "Order")
                    if oid != "o1":
                        w2.objs["o1"] = w2.objs.pop(oid)
                        w2.links = {(j, "o1" if a == oid else a, "o1" if b == oid else b) for (j, a, b) in w2.links}
                w = w2
                if last and list(mv.abstract(w)) != c["expected"]["state"]:
                    return False
        except Exception:                       # a failure of the effect is a detection too
            return False
    return True


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    model, _, _ = mv.load()
    cases = [c for c in json.loads((HERE / "generated/cases.json").read_text(encoding="utf-8"))["tests"]
             if c["kind"] != "violation"]
    lines = mv.CT.read_text(encoding="utf-8").split("\n")
    rows = []
    for kind, op, ln, text, mut in mutants(lines):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "m.ct"
            p.write_text("\n".join(mut), encoding="utf-8")
            try:
                _, contracts, _ = parse_contracts(str(p))
            except SystemExit:
                rows.append({"operator": kind, "operation": op, "mutation": text, "A": True, "B": True})
                continue
        a = not run_cases(model, contracts, cases, strict=False)
        b = a or not run_cases(model, contracts, cases, strict=True)
        rows.append({"operator": kind, "operation": op, "mutation": text, "A": a, "B": b})
    print(f"Tests (transitions and refusals): {len(cases)}; mutants: {len(rows)}")
    for kind in ("DE", "RV", "ED", None):
        rs = [r for r in rows if kind is None or r["operator"] == kind]
        na, nb = sum(r["A"] for r in rs), sum(r["B"] for r in rs)
        print(f"  {kind or 'Total'}: mutants {len(rs)}; oracle A detects {na} ({100 * na / len(rs):.1f} %); "
              f"oracle B — {nb} ({100 * nb / len(rs):.1f} %)")
    print("\nNot detected by oracle A (groups):")
    grp = collections.Counter((r["operator"], r["mutation"].split(" ⇒ ")[0][:60] if r["operator"] != "ED"
                               else r["mutation"]) for r in rows if not r["A"])
    for (k, m), n in sorted(grp.items()):
        print(f"  {k} {m}: {n}")
    print("\nNot detected even by oracle B:")
    for r in rows:
        if not r["B"]:
            print(f"  {r['operator']} {r['operation']}: {r['mutation']}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(rows, ensure_ascii=False, indent=1),
                                                                 encoding="utf-8")


if __name__ == "__main__":
    main()

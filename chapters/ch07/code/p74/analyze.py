"""Section 7.4. Summary analysis of the experiment results (from eval_summary.json and the logs in runs/).

  python -I chapters/ch07/code/p74/analyze.py
Prints: typology of validity errors (all invalid answers), the effect of repair, stability of repeats and the
relation between text similarity and the oracle verdict.
"""
import collections
import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
S = json.loads((HERE / "eval_summary.json").read_text(encoding="utf-8"))
CONFS = [c for c in S if not c.startswith("_")]


def runs(conf):
    return {r["id"]: r for r in map(json.loads, (HERE / "runs" / f"{conf}.jsonl").read_text(encoding="utf-8").splitlines())}


def kind(row):
    """Category of a validity error (typology of 7.4.6)."""
    t, m = row["ocl"], row["msg"]
    if m.startswith("non-standard") or "(null)" in m:
        return "GE10 non-standard construct passed by the engine"
    if not re.search(r"\bcontext\b", t):
        return "GE1 no context"
    if "Unrecognized context" in m:
        return "GE2 invented context class"
    if re.search(r"[A-Za-z]\u02bc|\u02bc[A-Za-z]|[A-Za-z]\u2019[A-Za-z]", t):
        return "GE3 apostrophe in an identifier"
    if "Unrecognized variable" in m:
        name = re.search(r"Unrecognized variable: \((.*?)\)", m).group(1)
        lits = {"created", "paid", "preparing", "ready", "handedToCourier", "delivered", "cancelled",
                "payment", "refund", "card", "cash", "wallet"}
        if name in lits:
            return "GE4 unqualified enumeration literal"
        return "GE5 invented or inaccessible name"
    if re.search(r"Cannot find operation \((>=|<=|>|<|=|\+|-)\(.*?\)\) for the type \((Money|DateTime|OrderCode)", m):
        return "GE6 data type as primitive"
    if "Cannot find operation" in m or "Collection sum" in m:
        return "GE7 non-existent operation or signature"
    if "collection" in m:
        return "GE8 single value as collection"
    return "GE9 syntax of other languages (grammar)"


def main():
    print("=== Typology of validity errors (invalid answers by configuration)")
    tab = collections.defaultdict(collections.Counter)
    for c in CONFS:
        for r in S[c]["rows"]:
            if not r["valid"]:
                tab[kind(r)][c] += 1
    cols = [c for c in CONFS if "-t" not in c]
    print("category".ljust(50) + "".join(c.rjust(7) for c in cols) + "   total")
    for k in sorted(tab):
        print(k.ljust(50) + "".join(str(tab[k][c]).rjust(7) for c in cols) + f"  {sum(tab[k][c] for c in cols):6}")

    print("\n=== Repair by the engine (en-R)")
    rr = runs("en-R")
    fixed = [k for k, r in rr.items() if len(r["history"]) > 1]
    after = {r["id"]: r for r in S["en-R"]["rows"]}
    ok = [k for k in fixed if after[k]["valid"]]
    better = [k for k in fixed if after[k]["verdict"] == "equivalent"]
    print(f"en-R: repaired {len(fixed)} ({', '.join(fixed)}); became valid {len(ok)}; of them equivalent "
          f"{len(better)} ({', '.join(better)}); repair iterations {sum(len(r['history']) - 1 for r in rr.values())}")

    print("\n=== Analyst's answers (en-RA relative to en-R)")
    rr = runs("en-RA")
    a = {r["id"]: r for r in S["en-RA"]["rows"]}
    b = {r["id"]: r for r in S["en-R"]["rows"]}
    asked = {k: sum(1 for h in r["history"] if h.get("kind") == "repair (analyst)") for k, r in rr.items()}
    print(f"questions to the analyst: {sum(asked.values())} for {sum(1 for v in asked.values() if v)} specifications")
    for k in a:
        if a[k]["verdict"] != b[k]["verdict"]:
            print(f"  {k:4} {b[k]['verdict']:15} -> {a[k]['verdict']:15} (questions {asked[k]})")

    print("\n=== Stability: en-P with temperature 0.7, three seeds")
    seeds = [c for c in CONFS if c.startswith("en-P-t")]
    ok = {c: {r["id"] for r in S[c]["rows"] if r["verdict"] == "equivalent"} for c in seeds}
    allok = set.intersection(*ok.values())
    anyok = set.union(*ok.values())
    t0 = {r["id"] for r in S["en-P"]["rows"] if r["verdict"] == "equivalent"}
    print(f"correct in each repeat: {[len(v) for v in ok.values()]}; in all three {len(allok)}; "
          f"in at least one (pass@3) {len(anyok)}; at temperature 0: {len(t0)}")
    print(f"  unstable (not correct in all): {', '.join(sorted(anyok - allok))}")
    texts = collections.defaultdict(set)
    for c in seeds:
        for r in S[c]["rows"]:
            texts[r["id"]].add(re.sub(r"\s+", " ", r["ocl"]))
    print(f"  distinct answer texts per specification: mean "
          f"{sum(len(v) for v in texts.values()) / len(texts):.2f}; identical in all three: "
          f"{sum(1 for v in texts.values() if len(v) == 1)}")

    print("\n=== Text similarity and verdict (all valid and invalid answers of the main configurations)")
    rows = [r for c in cols for r in S[c]["rows"]]
    eq = [r["sim"] for r in rows if r["verdict"] == "equivalent"]
    ne = [r["sim"] for r in rows if r["valid"] and r["verdict"] not in ("equivalent", "not evaluable")]
    inv = [r["sim"] for r in rows if not r["valid"]]

    def st(x):
        x = sorted(x)
        return f"n={len(x)}, mean {sum(x) / len(x):.2f}, median {x[len(x) // 2]:.2f}, min {x[0]:.2f}, max {x[-1]:.2f}"
    print("equivalent:            " + st(eq))
    print("valid, not equivalent: " + st(ne))
    print("invalid:               " + st(inv))
    hi_wrong = sum(1 for x in ne if x >= 0.85)
    lo_right = sum(1 for x in eq if x < 0.6)
    print(f"valid wrong with similarity >= 0.85: {hi_wrong} of {len(ne)}; correct with similarity < 0.6: {lo_right} of {len(eq)}")
    # area under ROC: probability that a random correct answer is more similar than a random valid wrong one
    auc = sum((a > b) + 0.5 * (a == b) for a in eq for b in ne) / (len(eq) * len(ne))
    print(f"AUC (correct against valid wrong): {auc:.2f}")
    best = max(((t, sum(1 for x in eq if x >= t) + sum(1 for x in ne if x < t)) for t in [i / 100 for i in range(101)]),
               key=lambda p: p[1])
    print(f"best similarity threshold {best[0]:.2f}: correct classification {best[1]} of {len(eq) + len(ne)} "
          f"({100 * best[1] / (len(eq) + len(ne)):.1f} %)")


if __name__ == "__main__":
    main()

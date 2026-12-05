"""Exercise 1.4-6. trace_check.py with a correspondence glossary (error R6 "implicit renaming", Table 1.31).

  python solutions/ch01/1.4/trace_check_glossary.py <analysis.puml> <design.puml> <code.py> [--glossary glossary.csv]

The glossary is a CSV (separator ";", lines starting with # are comments):
  analysis;implementation;justification
  Money.total;Money.kopiykas;the amount is stored in kopiykas
  Payment.method;<subclasses>CardPayment|CashPayment;enumeration attribute → generalisation
  Courier;<identifier>Order.courier_id;a concept outside the aggregate — by identifier
Kinds of implementation: Class.member (renaming), <subclasses>A|B, <identifier>Class.field, <out of scope>.
A documented correspondence is not counted as a gap, but it is CHECKED: if the glossary target is missing
in the design or in the code, the glossary line is marked stale and counted as a gap.
Without --glossary the output matches tools/trace_check.py.
"""
import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
from trace_check import norm, parse_code, parse_puml  # noqa: E402


def read_glossary(path):
    if not path:
        return {}
    lines = [ln for ln in Path(path).read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
    return {norm(r["analysis"]): (r["analysis"], r["implementation"].strip(), r.get("justification", "").strip())
            for r in csv.DictReader(lines, delimiter=";")}


def target_exists(target, pr, code):
    """Is the glossary target present both in the design and in the code? Returns (yes/no, explanation)."""
    pr_n, code_n = {norm(k): k for k in pr}, {norm(k): k for k in code}

    def member(cls, name):
        p, k = pr_n.get(norm(cls)), code_n.get(norm(cls))
        in_pr = bool(p) and norm(name) in {norm(m[1]) for m in pr[p]["members"]}
        in_code = bool(k) and norm(name) in {norm(x) for x in code[k]["attrs"] | code[k]["ops"]}
        return in_pr and in_code, f"{cls}.{name} [design {'+' if in_pr else '−'}, code {'+' if in_code else '−'}]"

    if target.startswith("<out of scope>"):
        return True, "outside the use case"
    if target.startswith("<subclasses>"):
        classes = target.removeprefix("<subclasses>").split("|")
        found = [c for c in classes if norm(c) in pr_n and norm(c) in code_n]
        return len(found) == len(classes), "subclasses " + ", ".join(f"{c}{'' if c in found else ' (−)'}" for c in classes)
    if target.startswith("<identifier>"):
        cls, _, field = target.removeprefix("<identifier>").partition(".")
        return member(cls, field)
    cls, _, name = target.partition(".")
    if not name:
        return norm(cls) in pr_n and norm(cls) in code_n, cls
    return member(cls, name)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("analysis"), ap.add_argument("design"), ap.add_argument("code")
    ap.add_argument("--glossary")
    args = ap.parse_args()
    an, an_as = parse_puml(args.analysis)
    pr, pr_as = parse_puml(args.design)
    code = parse_code(args.code)
    gl = read_glossary(args.glossary)
    used = set()
    pr_n, code_n = {norm(k): k for k in pr}, {norm(k): k for k in code}
    st = dict(classes=0, in_design=0, in_code=0, by_gl=0, attrs=0, attr_kept=0, attr_gl=0, stale=0)

    def via_glossary(key):
        if key not in gl:
            return None
        used.add(key)
        ok, explanation = target_exists(gl[key][1], pr, code)
        if not ok:
            st["stale"] += 1
        return ok, explanation, gl[key][2]

    print("1. Analysis model concepts")
    for name, c in an.items():
        st["classes"] += 1
        p, k = pr_n.get(norm(name)), code_n.get(norm(name))
        st["in_design"] += bool(p)
        st["in_code"] += bool(k)
        line = f"  {name}: design {'+' if p else '−'}, code {'+' if k else '−'}"
        if not (p and k):
            g = via_glossary(norm(name))
            if g:
                st["by_gl"] += g[0]
                line += f"  ↔ glossary: {g[1]}{'' if g[0] else '  STALE GLOSSARY LINE'} ({g[2]})"
        print(line)
        out = []
        for kind, a, _ in c["members"]:
            if kind != "attr":
                continue
            st["attrs"] += 1
            pm = {norm(x[1]): x[0] for x in pr[p]["members"]} if p else {}
            in_p = norm(a) in pm
            in_k = bool(k) and norm(a) in {norm(x) for x in code[k]["attrs"] | code[k]["ops"]}
            if in_p and in_k:
                st["attr_kept"] += 1
                out.append(a + (" (operation)" if pm[norm(a)] == "op" else ""))
                continue
            g = via_glossary(norm(f"{name}.{a}"))
            if g and g[0]:
                st["attr_gl"] += 1
                out.append(f"{a} ↔ {g[1]} (glossary: {g[2]})")
            elif g:
                out.append(f"{a} ↔ {g[1]}  STALE GLOSSARY LINE")
            else:
                out.append(f"{a} [design {'+' if in_p else '−'}, code {'+' if in_k else '−'}]")
        if out:
            print(f"      attributes: {'; '.join(out)}")

    print("\n2. Analysis model associations")
    for a, rel, b, label in an_as:
        pa, pb = pr_n.get(norm(a)), pr_n.get(norm(b))
        how = "not realised within the use case"
        if pa and pb and any({x[0], x[2]} == {pa, pb} for x in pr_as):
            r = next(x for x in pr_as if {x[0], x[2]} == {pa, pb})
            how = "composition in the design" if "*" in r[1] else (
                "aggregation/association in the design" if "o" in r[1] else "association in the design")
        else:
            for src, dst in ((pa, b), (pb, a)):
                field = next((m[1] for m in pr[src]["members"] if norm(m[1]) == norm(dst) + "id"), None) if src else None
                if field:
                    how = f"by identifier {src}.{field}"
        print(f"  {a} {rel} {b} «{label.rstrip(' >')}»:\n      {how}")

    print("\n3. Design classes with no analysis counterpart (design artefacts)")
    for p, c in pr.items():
        if norm(p) not in {norm(x) for x in an}:
            print(f"  {p} «{c['stereo'] or c['kind']}» → code: {code_n.get(norm(p), '—')}")

    print("\n4. Design → code: operations and attributes")
    diffs = 0
    for p, c in pr.items():
        k = code_n.get(norm(p))
        if not k:
            print(f"  {p}: no such class in the code")
            diffs += 1
            continue
        for kind, m, _ in c["members"]:
            if kind == "lit":
                continue
            members_ = code[k]["ops"] if kind == "op" else code[k]["attrs"] | code[k]["ops"]
            if norm(m) not in {norm(x) for x in members_}:
                print(f"  {p}.{m} ({'operation' if kind == 'op' else 'attribute'}): missing in the code")
                diffs += 1
    for k in code:
        if norm(k) not in pr_n and norm(k) not in {norm(x) for x in an}:
            print(f"  Code class outside the models: {k}")
            diffs += 1
    if not diffs:
        print("  no differences")

    if gl:
        unused = [gl[k][0] for k in gl if k not in used]
        print("\n5. Correspondence glossary")
        print(f"  lines {len(gl)}; applied {len(used)}; stale (target missing) {st['stale']}")
        for u in unused:
            print(f"  not needed (the concept is traced directly or absent in the analysis): {u}")

    print(f"\nSummary: analysis concepts {st['classes']} (in design {st['in_design']}, in code {st['in_code']}"
          + (f", {st['by_gl']} more by glossary" if gl else "") + ");\n"
          f"analysis attributes {st['attrs']} (traced to code {st['attr_kept']}"
          + (f", {st['attr_gl']} more by glossary" if gl else "") + f"); design→code differences {diffs}"
          + (f"; stale glossary lines {st['stale']}" if gl else ""))
    sys.exit(1 if st["stale"] else 0)


if __name__ == "__main__":
    main()

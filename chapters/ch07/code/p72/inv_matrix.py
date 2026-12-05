"""Section 7.2. The “operation × invariant” preservation matrix.

  python -I chapters/ch07/code/p72/inv_matrix.py <domain.puml> <contracts.ct> <delivery.ocl> [--json out.json]

Invariant I touches operation O (obligation “O preserves I”) if the frame of O (“changes:”) contains
  * a property Class.f that I reads (by navigation or through a def definition), or
  * a class X whose instances O creates, and I has context X or reads a property of X or a role leading to X.
The other pairs need no check: the operation changes nothing the invariant depends on (the frame principle).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
from ssd_check import Model, load_ocl, parse_contracts, parse_domain  # noqa: E402
from ocl_mini import names_in  # noqa: E402


def reads(model, cls, ast):
    """The set of “Class.property” an expression reads. The type of every subexpression is inferred from the model,
    so identical property names of different classes (Payment.amount and Money.total) are not mixed."""
    out = set()

    def typ(c, n):
        a = model.attrs(c).get(n)
        if a:
            return a["type"]
        r = model.roles.get((c, n))
        return r[3] if r else None

    def walk(node, env):
        if not isinstance(node, tuple):
            return None
        k = node[0]
        if k == "var":
            return env.get(node[1])
        if k == "nav":
            c = walk(node[1], env)
            n = node[2]
            if c is None:
                return None
            if (c, n) in model.defs:
                walk(model.derive[(c, n)], {"self": c})
                return None
            if typ(c, n):
                out.add(f"{c}.{n}")
            return typ(c, n)
        if k == "call" and node[2] == "allInstances" and node[1][0] == "var":
            return node[1][1]
        if k == "iter":
            c = walk(node[1], env)
            walk(node[4], {**env, (node[3] or "self"): c})
            return c if node[2] in ("select", "reject", "sortedBy", "any") else None
        for x in node[1:]:
            if isinstance(x, tuple):
                walk(x, env)
            elif isinstance(x, list):
                for y in x:
                    walk(y, env)
        return None

    walk(ast, {"self": cls})
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    dom = parse_domain(sys.argv[1])
    roles, contracts, _ = parse_contracts(sys.argv[2])
    model = Model(dom, roles)
    load_ocl(sys.argv[3], model)
    invs = [(cls, name, reads(model, cls, ast)) for cls, name, ast, _ in model.invs if cls not in dom["datatypes"]]
    target = {f"{c}.{r}": t for (c, r), (_, _, _, t) in model.roles.items()}
    ops = [c for c in contracts if c.changes and c.changes != "none"]
    rows, total = [], 0
    for c in ops:
        frame = {s.strip() for s in c.changes.split(",")}
        created = {f for f in frame if "." not in f}
        row = []
        for cls, name, rd in invs:
            hit = sorted(frame & rd)
            for x in created:
                if cls == x or any(f.startswith(x + ".") for f in rd) or any(target.get(f) == x for f in rd):
                    hit.append(f"+{x}")
            row.append(hit)
            total += bool(hit)
        rows.append((c.name, row))
    short = [n.split("_")[0] for _, n, _ in invs]
    print("operation".ljust(22), " ".join(s.rjust(3) for s in short), " Σ")
    for op, row in rows:
        print(op.ljust(22), " ".join(("■" if h else "·").rjust(3) for h in row), f"{sum(bool(h) for h in row):2}")
    print("Σ".ljust(22), " ".join(str(sum(bool(r[i]) for _, r in rows)).rjust(3) for i in range(len(invs))))
    n = len(ops) * len(invs)
    print(f"\nOperations with a frame: {len(ops)}; invariants: {len(invs)}; pairs: {n}; obligations: {total} "
          f"({100 * total / n:.1f} %); need no check: {n - total}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(
            {"invariants": [n for _, n, _ in invs], "contexts": [c for c, _, _ in invs],
             "operations": [op for op, _ in rows], "matrix": [row for _, row in rows]}, ensure_ascii=False, indent=1),
            encoding="utf-8")


if __name__ == "__main__":
    main()

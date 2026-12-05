"""Section 8.2. Mutation analysis of delivery.py with three oracles.

  python -I chapters/ch08/code/p82/mutate.py [--json out.json]

Mutants (operators are applied to method bodies of delivery.py; checks.py is not mutated):
  RS — remove a statement (assignment, call, return → pass);
  EL — replace an enumeration literal (Status/PaymentMethod/Kind) with the next value;
  CR — replace a comparison operator (== ↔ !=, < ↔ <=, > ↔ >=, is ↔ is not, in ↔ not in);
  LO — replace a logical operator (and ↔ or) or remove not;
  AC — change a numeric constant (n → n + 1) or an arithmetic operator (+ ↔ −, * → +).
Oracles (on the 94 checks generated in 7.3):
  A — only the expectations of the tests (abstract state, names of refusals, negative snapshots);
  B — A + contract postconditions at run time;
  C — B + invariants of delivery_v7.ocl after every system operation.
"""
import ast
import collections
import copy
import json
import sys
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checks  # noqa: E402
import run_cases  # noqa: E402
import extra_tests  # noqa: E402

SRC_PATH = Path(sys.argv[sys.argv.index("--src") + 1]) if "--src" in sys.argv else HERE / "delivery.py"
SRC = SRC_PATH.read_text(encoding="utf-8")
ENUMS = {"Status": ["created", "paid", "preparing", "ready", "handedToCourier", "delivered", "cancelled"],
         "PaymentMethod": ["card", "cash", "wallet"], "Kind": ["payment", "refund"]}
CMP = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt,
       ast.Is: ast.IsNot, ast.IsNot: ast.Is, ast.In: ast.NotIn, ast.NotIn: ast.In}
SKIP_FUNCS = {"refuse_if", "__init__"}          # the refusal helper; constructors of invented classes are below
KEEP_INIT = {"Order", "System"}               # constructors holding domain logic


def in_scope(tree):
    """Functions whose bodies are mutated: methods of domain classes and controllers."""
    out = []
    for cls in tree.body:
        if isinstance(cls, ast.ClassDef) and cls.name not in ENUMS and cls.name not in ("OperationRefused", "Money", "Address"):
            for f in cls.body:
                if isinstance(f, ast.FunctionDef) and (f.name not in SKIP_FUNCS or cls.name in KEEP_INIT):
                    if cls.name in ("Clock", "NumberGenerator", "OrderRepository", "PaymentGateway") and \
                            f.name == "__init__":
                        continue
                    out.append((cls.name, f))
    return out


def mutation_points(tree):
    pts = []
    for cls, f in in_scope(tree):
        for node in ast.walk(f):
            if isinstance(node, (ast.Assign, ast.AugAssign, ast.Return, ast.Expr)) and node is not f.body[0] or \
                    (isinstance(node, (ast.Assign, ast.AugAssign, ast.Return)) and node is f.body[0]):
                if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
                    continue                                     # a docstring
                pts.append(("RS", cls, f.name, node, None))
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in ENUMS:
                vals = ENUMS[node.value.id]
                if node.attr in vals:
                    pts.append(("EL", cls, f.name, node, vals[(vals.index(node.attr) + 1) % len(vals)]))
            if isinstance(node, ast.Compare):
                for i, op in enumerate(node.ops):
                    if type(op) in CMP:
                        pts.append(("CR", cls, f.name, node, i))
            if isinstance(node, ast.BoolOp):
                pts.append(("LO", cls, f.name, node, "boolop"))
            if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
                pts.append(("LO", cls, f.name, node, "not"))
            if isinstance(node, ast.Constant) and type(node.value) in (int, float) and not isinstance(node.value, bool):
                pts.append(("AC", cls, f.name, node, "const"))
            if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult)):
                pts.append(("AC", cls, f.name, node, "binop"))
    return pts


def apply(tree, idx):
    """A copy of the tree with one mutation at point idx; returns (tree, description)."""
    t = copy.deepcopy(tree)
    kind, cls, fn, node, arg = mutation_points(t)[idx]
    line = node.lineno
    if kind == "RS":
        for parent in ast.walk(t):
            for name, value in ast.iter_fields(parent):
                if isinstance(value, list) and node in value:
                    value[value.index(node)] = ast.copy_location(ast.Pass(), node)
        desc = "removed: " + ast.unparse(node)[:70]
    elif kind == "EL":
        old = node.attr
        node.attr = arg
        desc = f"{node.value.id}.{old} → {arg}"
    elif kind == "CR":
        old = node.ops[arg]
        node.ops[arg] = CMP[type(old)]()
        desc = f"{type(old).__name__} → {type(node.ops[arg]).__name__} in \"{ast.unparse(node)[:60]}\""
    elif kind == "LO" and arg == "boolop":
        node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
        desc = f'and/or in "{ast.unparse(node)[:60]}"'
    elif kind == "LO":
        for parent in ast.walk(t):
            for name, value in ast.iter_fields(parent):
                if value is node:
                    setattr(parent, name, node.operand)
                elif isinstance(value, list) and node in value:
                    value[value.index(node)] = node.operand
        desc = f'removed not in "{ast.unparse(node)[:60]}"'
    elif arg == "const":
        old = node.value
        node.value = old + 1
        desc = f"constant {old} → {old + 1}"
    else:
        old = type(node.op).__name__
        node.op = ast.Sub() if isinstance(node.op, ast.Add) else ast.Add()
        desc = f'{old} → {type(node.op).__name__} in "{ast.unparse(node)[:60]}"'
    ast.fix_missing_locations(t)
    return t, kind, cls, fn, line, desc


def load(tree):
    mod = types.ModuleType("delivery")
    mod.__dict__["__name__"] = "delivery"
    exec(compile(tree, "delivery_mutant.py", "exec"), mod.__dict__)
    return mod


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    tree = ast.parse(SRC)
    n = len(mutation_points(tree))
    rows = []
    t0 = time.time()
    for i in range(n):
        mt, kind, cls, fn, line, desc = apply(tree, i)
        try:
            m = load(mt)
        except Exception as e:                     # the mutant does not compile: not counted
            continue
        res = {}
        for name, post, inv in (("A", False, False), ("B", True, False), ("C", True, True)):
            checks.POST, checks.INV = post, inv
            failed = run_cases.run_all(m, checks)
            res[name] = len(failed) > 0
            res[name + "_tests"] = len(failed)
        extra = extra_tests.run_extra(m, checks)                 # mode C: postconditions and invariants on
        res["D"] = res["C"] or bool(extra)
        res["D_checks"] = extra
        rows.append({"operator": kind, "class": cls, "method": fn, "line": line, "mutation": desc, **res})
    checks.POST = checks.INV = False
    print(f"Mutants: {len(rows)} (mutation points {n}); time {time.time() - t0:.0f} s")
    print(f"{'operator':10} {'mutants':>8} {'A':>12} {'B':>12} {'C':>12} {'D':>12}")
    for k in ("RS", "EL", "CR", "LO", "AC", None):
        rs = [r for r in rows if k is None or r["operator"] == k]
        if not rs:
            continue
        line = f"{k or 'Total':10} {len(rs):8}"
        for o in "ABCD":
            c = sum(r[o] for r in rs)
            line += f" {c:4} ({100 * c / len(rs):4.1f} %)"
        print(line)
    print("\nDetected only by contracts (not by tests A):")
    for r in rows:
        if not r["A"] and r["C"]:
            via = "postcondition" if r["B"] else "invariant"
            print(f"  [{r['operator']}] {r['class']}.{r['method']} (line {r['line']}): {r['mutation']} — {via}")
    print("\nSurvived oracle C (in brackets the complementary checks that detected them; “—” survived oracle D too):")
    for r in rows:
        if not r["C"]:
            print(f"  [{r['operator']}] {r['class']}.{r['method']} (line {r['line']}): {r['mutation']} "
                  f"({', '.join(r['D_checks']) or '—'})")
    by_cls = collections.defaultdict(lambda: [0, 0, 0, 0, 0])
    for r in rows:
        b = by_cls[r["class"]]
        b[0] += 1
        b[1] += r["A"]
        b[2] += r["B"]
        b[3] += r["C"]
        b[4] += r["D"]
    print("\nBy class (mutants; detected A/B/C/D):")
    for k, (t, a, b, c, d) in sorted(by_cls.items(), key=lambda x: -x[1][0]):
        print(f"  {k:22} {t:4}  {a:4} {b:4} {c:4} {d:4}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(rows, ensure_ascii=False, indent=1),
                                                                 encoding="utf-8")


if __name__ == "__main__":
    main()

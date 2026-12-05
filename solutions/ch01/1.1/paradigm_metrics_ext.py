"""Exercise 1.1-4. Extension of paradigm_metrics.py with checks 2–4 of the checklist of 1.1.6.

  python solutions/ch01/1.1/paradigm_metrics_ext.py <file.py> [...] [--max-methods 10]

Check 2: the depth of the implementation hierarchy (DIT, root = 0) is at most 2 ("two or three levels" of classes);
         only classes of the same module count (ABC, Protocol, object are ignored).
Check 3: classes with only fields and accessors, without behaviour (a sign of an anaemic model): no methods other
         than __init__/__repr__/__eq__ and properties that only return an attribute.
Check 4: classes with too many methods (a sign of a "God class"), threshold --max-methods.
Async methods, which the base version does not count, are counted too.
"""
import ast
import sys

sys.stdout.reconfigure(encoding="utf-8")
SERVICE = {"__init__", "__repr__", "__eq__", "__hash__", "__str__", "__post_init__"}


def methods_of(c):
    return [m for m in c.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]


def accessor_only(m):
    """The method is an accessor: one return of a self attribute or one assignment to a self attribute."""
    body = [n for n in m.body if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]
    if len(body) != 1:
        return False
    n = body[0]
    if isinstance(n, ast.Return) and isinstance(n.value, ast.Attribute):
        return True
    return isinstance(n, ast.Assign) and all(isinstance(t, ast.Attribute) for t in n.targets)


def analyse(path, max_methods):
    tree = ast.parse(open(path, encoding="utf-8").read())
    classes = {n.name: n for n in tree.body if isinstance(n, ast.ClassDef)}

    def dit(name, seen=()):
        """Chidamber–Kemerer DIT: the root of the module hierarchy has depth 0."""
        c = classes.get(name)
        parents = [b.id for b in c.bases if isinstance(b, ast.Name) and b.id in classes and b.id not in seen]
        return max((1 + dit(b, seen + (name,)) for b in parents), default=0)

    report = []
    for name, c in classes.items():
        ms = methods_of(c)
        behaviour = [m for m in ms if m.name not in SERVICE and not accessor_only(m)]
        abstract = any(isinstance(b, ast.Name) and b.id in ("ABC", "Protocol") for b in c.bases)
        if dit(name) > 2:
            report.append(f"  [2] {name}: hierarchy depth {dit(name)} > 2")
        if not behaviour and not abstract and not any(isinstance(b, ast.Name) and b.id in classes for b in c.bases):
            report.append(f"  [3] {name}: only data/access, no behaviour (anaemic class)")
        if len(ms) > max_methods:
            report.append(f"  [4] {name}: {len(ms)} methods > {max_methods} (God class)")
    return classes, report, max((dit(n) for n in classes), default=0)


if __name__ == "__main__":
    args = sys.argv[1:]
    threshold = 10
    if "--max-methods" in args:
        i = args.index("--max-methods")
        threshold = int(args[i + 1])
        del args[i:i + 2]
    for p in args:
        classes, report, depth = analyse(p, threshold)
        label = p.replace("\\", "/").split("/")[-1]
        print(f"{label}: classes {len(classes)}, maximum hierarchy depth {depth}")
        print("\n".join(report) if report else "  checks 2–4: no violations")

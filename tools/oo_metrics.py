"""Chidamber-Kemerer object-oriented metrics (simplified) for the classes of a Python module, via AST.

Usage:  python tools/oo_metrics.py <module.py> [<module2.py> ...]

For every class:
  DIT  - depth of inheritance tree (classes of the module; ABC/object = 0);
  NOC  - number of immediate children in the module;
  WMC  - number of methods defined in the class (method weight = 1);
  CBO  - number of other module classes referenced by the class body (base classes excluded);
  LCOM - LCOM1 (abstract methods excluded): method pairs sharing no self attribute minus pairs sharing one (not below 0).
Module summary: classes, methods, mean DIT/WMC, total CBO, duplicated methods
(AST-identical bodies in different classes), lines of code (blank and comment lines excluded).
"""
import ast
import sys
from itertools import combinations
from pathlib import Path


def self_attributes(method: ast.FunctionDef) -> set[str]:
    return {n.attr for n in ast.walk(method)
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "self"}


def analyse(path: Path):
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    classes = {n.name: n for n in tree.body if isinstance(n, ast.ClassDef)}
    parents = {name: [b.id for b in cls.bases if isinstance(b, ast.Name) and b.id in classes]
              for name, cls in classes.items()}

    def dit(name):
        return 0 if not parents[name] else 1 + max(dit(base) for base in parents[name])

    rows = []
    bodies: dict[str, list[str]] = {}
    for name, cls in classes.items():
        methods = [n for n in cls.body if isinstance(n, ast.FunctionDef)]
        for m in methods:
            key = ast.dump(ast.Module(body=m.body, type_ignores=[]))
            bodies.setdefault(key, []).append(f"{name}.{m.name}")
        names = {n.id for n in ast.walk(cls) if isinstance(n, ast.Name)} | \
                {n.value for n in ast.walk(cls) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        cbo = len((names & set(classes)) - set(parents[name]) - {name})
        concrete = [m for m in methods if not any(
            getattr(d, 'id', getattr(d, 'attr', '')) == 'abstractmethod' for d in m.decorator_list)]
        attrs = [self_attributes(m) for m in concrete]
        p = sum(1 for a, b in combinations(attrs, 2) if not (a & b))
        q = sum(1 for a, b in combinations(attrs, 2) if a & b)
        noc = sum(1 for base in parents.values() if name in base)
        rows.append((name, dit(name), noc, len(methods), cbo, max(p - q, 0)))
    duplicates = sum(len(v) for v in bodies.values() if len(v) > 1 and len({x.split('.')[0] for x in v}) > 1)
    loc = sum(1 for r in source.splitlines() if r.strip() and not r.strip().startswith(("#", '"""')))
    return rows, duplicates, loc


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    for arg in sys.argv[1:]:
        path = Path(arg)
        rows, duplicates, loc = analyse(path)
        print(f"== {path.name}")
        print(f"{'Class':<26}{'DIT':>4}{'NOC':>5}{'WMC':>5}{'CBO':>5}{'LCOM':>6}")
        for r in rows:
            print(f"{r[0]:<26}{r[1]:>4}{r[2]:>5}{r[3]:>5}{r[4]:>5}{r[5]:>6}")
        n = len(rows)
        print(f"Summary: classes {n}; methods {sum(r[3] for r in rows)}; "
              f"max DIT {max(r[1] for r in rows)}; mean WMC {sum(r[3] for r in rows) / n:.2f}; "
              f"total CBO {sum(r[4] for r in rows)}; duplicated methods {duplicates}; LOC {loc}")
        print()


if __name__ == "__main__":
    main()

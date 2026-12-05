"""Exercise 2.1-4. Compare class fields: generated_uc1.py (ToPythonIds) ↔ uc1.py (1.4.4, version v2)
and, as a control, the original toPython transformation (chapters/ch02/code/generated_domain.py).

  python solutions/ch02/2.1/compare_uc1.py
"""
import ast
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def fields(path: Path) -> dict[str, list[str]]:
    """Class fields: dataclass annotations and self._x / self.x assignments in __init__."""
    out = {}
    for c in [n for n in ast.parse(path.read_text(encoding="utf-8")).body if isinstance(n, ast.ClassDef)]:
        f = [n.target.id for n in c.body if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name)]
        for fn in [n for n in c.body if isinstance(n, ast.FunctionDef) and n.name == "__init__"]:
            for x in ast.walk(fn):
                if isinstance(x, (ast.Assign, ast.AnnAssign)):
                    for t in (x.targets if isinstance(x, ast.Assign) else [x.target]):
                        if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == "self":
                            f.append(t.attr.lstrip("_"))
        out[c.name] = f
    return out


gen = fields(HERE / "generated_uc1.py")
code = fields(ROOT / "chapters/ch01/code/p14/v2/uc1.py")
orig = fields(ROOT / "chapters/ch02/code/generated_domain.py")
print(f"{'Class':<20} {'ToPythonIds':<52} {'uc1.py':<52} match")
for cls in ("Order", "OrderItem", "Product", "Merchant", "Money", "Customer"):
    g, k = gen.get(cls, []), code.get(cls)
    same = "—" if k is None else ("yes" if set(g) == set(k) else f"no: only generated {sorted(set(g) - set(k))}, only code {sorted(set(k) - set(g))}")
    print(f"{cls:<20} {', '.join(g):<52} {', '.join(k) if k else '(no such class)':<52} {same}")
print("\nThe original toPython transformation (generated_domain.py) for comparison:")
for cls in ("Order", "OrderItem", "Product"):
    print(f"  {cls:<20} {', '.join(orig.get(cls, []))}")

"""Exercise 1.1-2. How many existing functions/classes change B modified and how many new ones it added (AST comparison)."""
import ast
import sys

sys.stdout.reconfigure(encoding="utf-8")


def units(path):
    tree = ast.parse(open(path, encoding="utf-8").read())
    out = {}
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            out[n.name] = ast.dump(n)
    return out


for old, new in [("order_procedural", "order_procedural_b"), ("order_oop", "order_oop_b"),
                    ("order_functional", "order_functional_b")]:
    a = units(f"chapters/ch01/code/{old}.py")
    b = units(f"solutions/ch01/1.1/{new}.py")
    changed = sorted(k for k in a if k in b and a[k] != b[k])
    added = sorted(k for k in b if k not in a)
    print(f"{old:<18} existing changed: {len(changed)} {changed}; new added: {len(added)} {added}")

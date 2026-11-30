"""Завдання 1.1-2. Скільки наявних функцій/класів змінено і скільки нових додано зміною Б (порівняння AST)."""
import ast
import sys

sys.stdout.reconfigure(encoding="utf-8")


def одиниці(path):
    tree = ast.parse(open(path, encoding="utf-8").read())
    out = {}
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            out[n.name] = ast.dump(n)
    return out


for стара, нова in [("order_procedural", "order_procedural_b"), ("order_oop", "order_oop_b"),
                    ("order_functional", "order_functional_b")]:
    a = одиниці(f"chapters/ch01/code/{стара}.py")
    b = одиниці(f"solutions/ch01/1.1/{нова}.py")
    змінені = sorted(k for k in a if k in b and a[k] != b[k])
    нові = sorted(k for k in b if k not in a)
    print(f"{стара:<18} змінено наявних: {len(змінені)} {змінені}; додано нових: {len(нові)} {нові}")

"""Завдання 2.1-4. Порівняння полів класів: generated_uc1.py (ToPythonIds) ↔ uc1.py (п. 1.4.4, версія v2)
і, для контролю, вихідна трансформація toPython (chapters/ch02/code/frozen-uk/generated_domain.py).

  python solutions/ch02/2.1/compare_uc1.py
"""
import ast
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ТУТ = Path(__file__).resolve().parent
КОРІНЬ = ТУТ.parents[2]


def поля(шлях: Path) -> dict[str, list[str]]:
    """Поля класів: анотації dataclass і присвоєння self._x / self.x у __init__."""
    out = {}
    for c in [n for n in ast.parse(шлях.read_text(encoding="utf-8")).body if isinstance(n, ast.ClassDef)]:
        f = [n.target.id for n in c.body if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name)]
        for fn in [n for n in c.body if isinstance(n, ast.FunctionDef) and n.name == "__init__"]:
            for x in ast.walk(fn):
                if isinstance(x, (ast.Assign, ast.AnnAssign)):
                    for t in (x.targets if isinstance(x, ast.Assign) else [x.target]):
                        if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == "self":
                            f.append(t.attr.lstrip("_"))
        out[c.name] = f
    return out


ген = поля(ТУТ / "generated_uc1.py")
код = поля(КОРІНЬ / "chapters/ch01/code/p14/v2/uc1.py")
стар = поля(КОРІНЬ / "chapters/ch02/code/frozen-uk/generated_domain.py")
print(f"{'Клас':<20} {'ToPythonIds':<52} {'uc1.py':<52} збіг")
for клас in ("Замовлення", "ПозиціяЗамовлення", "Товар", "Продавець", "Гроші", "Клієнт"):
    g, k = ген.get(клас, []), код.get(клас)
    збіг = "—" if k is None else ("так" if set(g) == set(k) else f"ні: лише ген. {sorted(set(g) - set(k))}, лише код {sorted(set(k) - set(g))}")
    print(f"{клас:<20} {', '.join(g):<52} {', '.join(k) if k else '(класу немає)':<52} {збіг}")
print("\nВихідна трансформація toPython (generated_domain.py) для порівняння:")
for клас in ("Замовлення", "ПозиціяЗамовлення", "Товар"):
    print(f"  {клас:<20} {', '.join(стар.get(клас, []))}")

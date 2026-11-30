"""Завдання 1.1-4. Розширення paradigm_metrics.py перевірками 2–4 контрольного переліку п. 1.1.6.

  python solutions/ch01/1.1/paradigm_metrics_ext.py <файл.py> [...] [--max-методів 10]

Перевірка 2: глибина ієрархії реалізації (DIT, корінь = 0) не більша за 2 («два-три рівні» класів) (рахуються лише класи цього ж модуля;
             ABC, Protocol, object не враховуються).
Перевірка 3: класи лише з полями й методами доступу без поведінки (ознака анемічної моделі): немає методів,
             крім __init__/__repr__/__eq__ і властивостей, що лише повертають атрибут.
Перевірка 4: класи з надмірною кількістю методів (ознака «божественного класу»), поріг --max-методів.
Також враховано async-методи, яких базова версія не рахує.
"""
import ast
import sys

sys.stdout.reconfigure(encoding="utf-8")
СЛУЖБОВІ = {"__init__", "__repr__", "__eq__", "__hash__", "__str__", "__post_init__"}


def методи(c):
    return [m for m in c.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]


def лише_доступ(m):
    """Метод є «геттером»: одне повернення атрибута self або присвоєння атрибуту self."""
    тіло = [n for n in m.body if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]
    if len(тіло) != 1:
        return False
    n = тіло[0]
    if isinstance(n, ast.Return) and isinstance(n.value, ast.Attribute):
        return True
    return isinstance(n, ast.Assign) and all(isinstance(t, ast.Attribute) for t in n.targets)


def аналіз(path, max_методів):
    tree = ast.parse(open(path, encoding="utf-8").read())
    класи = {n.name: n for n in tree.body if isinstance(n, ast.ClassDef)}

    def dit(name, seen=()):
        """DIT за Чідамбером–Кемерером: корінь ієрархії модуля має глибину 0."""
        c = класи.get(name)
        батьки = [b.id for b in c.bases if isinstance(b, ast.Name) and b.id in класи and b.id not in seen]
        return max((1 + dit(b, seen + (name,)) for b in батьки), default=0)

    звіт = []
    for name, c in класи.items():
        мм = методи(c)
        поведінка = [m for m in мм if m.name not in СЛУЖБОВІ and not лише_доступ(m)]
        абстрактний = any(isinstance(b, ast.Name) and b.id in ("ABC", "Protocol") for b in c.bases)
        if dit(name) > 2:
            звіт.append(f"  [2] {name}: глибина ієрархії {dit(name)} > 2")
        if not поведінка and not абстрактний and not any(isinstance(b, ast.Name) and b.id in класи for b in c.bases):
            звіт.append(f"  [3] {name}: лише дані/доступ без поведінки (анемічний клас)")
        if len(мм) > max_методів:
            звіт.append(f"  [4] {name}: {len(мм)} методів > {max_методів} (божественний клас)")
    return класи, звіт, max((dit(n) for n in класи), default=0)


if __name__ == "__main__":
    args = sys.argv[1:]
    поріг = 10
    if "--max-методів" in args:
        i = args.index("--max-методів")
        поріг = int(args[i + 1])
        del args[i:i + 2]
    for p in args:
        класи, звіт, глибина = аналіз(p, поріг)
        назва = p.replace("\\", "/").split("/")[-1]
        print(f"{назва}: класів {len(класи)}, максимальна глибина ієрархії {глибина}")
        print("\n".join(звіт) if звіт else "  перевірки 2–4: порушень немає")

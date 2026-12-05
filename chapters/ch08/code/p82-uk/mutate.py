"""Підрозділ 8.2. Мутаційний аналіз реалізації delivery.py трьома оракулами.

  python -I chapters/ch08/code/p82-uk/mutate.py [--json out.json]

Мутанти (оператори застосовано до тіл методів delivery.py; checks.py не мутується):
  ВІ — вилучити інструкцію (присвоєння, виклик, return → pass);
  ЗЛ — замінити літерал переліку (Статус/Спосіб/Вид) наступним значенням;
  ПО — замінити оператор порівняння (== ↔ !=, < ↔ <=, > ↔ >=, is ↔ is not, in ↔ not in);
  ЛО — замінити логічний оператор (and ↔ or) або прибрати not;
  АК — змінити числову константу (n → n + 1) чи арифметичний оператор (+ ↔ −, * → +).
Оракули (на 94 перевірках, згенерованих у 7.3):
  А — лише очікування тестів (абстрактний стан, імена відмов, негативні знімки);
  Б — А + постумови контрактів під час виконання;
  В — Б + інваріанти delivery_v7.ocl після кожної системної операції.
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
ENUMS = {"Статус": ["створено", "оплачено", "готується", "готово", "переданоКурʼєру", "доставлено", "скасовано"],
         "Спосіб": ["картка", "готівка", "гаманець"], "Вид": ["оплата", "повернення"]}
CMP = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt,
       ast.Is: ast.IsNot, ast.IsNot: ast.Is, ast.In: ast.NotIn, ast.NotIn: ast.In}
SKIP_FUNCS = {"відмова_якщо", "__init__"}          # службова функція відмови; конструктори штучних класів — нижче
KEEP_INIT = {"Замовлення", "Система"}               # конструктори, що містять логіку предметної області


def in_scope(tree):
    """Функції, тіла яких мутуються: методи класів предметної області й контролерів."""
    out = []
    for cls in tree.body:
        if isinstance(cls, ast.ClassDef) and cls.name not in ENUMS and cls.name not in ("ВідмоваОперації", "Гроші", "Адреса"):
            for f in cls.body:
                if isinstance(f, ast.FunctionDef) and (f.name not in SKIP_FUNCS or cls.name in KEEP_INIT):
                    if cls.name in ("Годинник", "ГенераторНомерів", "РепозиторійЗамовлень", "ПлатіжнийШлюз") and \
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
                    continue                                     # рядок документації
                pts.append(("ВІ", cls, f.name, node, None))
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in ENUMS:
                vals = ENUMS[node.value.id]
                if node.attr in vals:
                    pts.append(("ЗЛ", cls, f.name, node, vals[(vals.index(node.attr) + 1) % len(vals)]))
            if isinstance(node, ast.Compare):
                for i, op in enumerate(node.ops):
                    if type(op) in CMP:
                        pts.append(("ПО", cls, f.name, node, i))
            if isinstance(node, ast.BoolOp):
                pts.append(("ЛО", cls, f.name, node, "boolop"))
            if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
                pts.append(("ЛО", cls, f.name, node, "not"))
            if isinstance(node, ast.Constant) and type(node.value) in (int, float) and not isinstance(node.value, bool):
                pts.append(("АК", cls, f.name, node, "const"))
            if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult)):
                pts.append(("АК", cls, f.name, node, "binop"))
    return pts


def apply(tree, idx):
    """Копія дерева з однією мутацією у точці idx; повертає (дерево, опис)."""
    t = copy.deepcopy(tree)
    kind, cls, fn, node, arg = mutation_points(t)[idx]
    line = node.lineno
    if kind == "ВІ":
        for parent in ast.walk(t):
            for name, value in ast.iter_fields(parent):
                if isinstance(value, list) and node in value:
                    value[value.index(node)] = ast.copy_location(ast.Pass(), node)
        desc = "вилучено: " + ast.unparse(node)[:70]
    elif kind == "ЗЛ":
        old = node.attr
        node.attr = arg
        desc = f"{node.value.id}.{old} → {arg}"
    elif kind == "ПО":
        old = node.ops[arg]
        node.ops[arg] = CMP[type(old)]()
        desc = f"{type(old).__name__} → {type(node.ops[arg]).__name__} у «{ast.unparse(node)[:60]}»"
    elif kind == "ЛО" and arg == "boolop":
        node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
        desc = f"and/or у «{ast.unparse(node)[:60]}»"
    elif kind == "ЛО":
        for parent in ast.walk(t):
            for name, value in ast.iter_fields(parent):
                if value is node:
                    setattr(parent, name, node.operand)
                elif isinstance(value, list) and node in value:
                    value[value.index(node)] = node.operand
        desc = f"прибрано not у «{ast.unparse(node)[:60]}»"
    elif arg == "const":
        old = node.value
        node.value = old + 1
        desc = f"константа {old} → {old + 1}"
    else:
        old = type(node.op).__name__
        node.op = ast.Sub() if isinstance(node.op, ast.Add) else ast.Add()
        desc = f"{old} → {type(node.op).__name__} у «{ast.unparse(node)[:60]}»"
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
        except Exception as e:                     # мутант не компілюється — не враховується
            continue
        res = {}
        for name, post, inv in (("А", False, False), ("Б", True, False), ("В", True, True)):
            checks.POST, checks.INV = post, inv
            failed = run_cases.run_all(m, checks)
            res[name] = len(failed) > 0
            res[name + "_тестів"] = len(failed)
        extra = extra_tests.run_extra(m, checks)                 # режим В: постумови й інваріанти ввімкнено
        res["Г"] = res["В"] or bool(extra)
        res["Г_перевірки"] = extra
        rows.append({"оператор": kind, "клас": cls, "метод": fn, "рядок": line, "мутація": desc, **res})
    checks.POST = checks.INV = False
    print(f"Мутантів: {len(rows)} (точок мутації {n}); час {time.time() - t0:.0f} с")
    print(f"{'оператор':10} {'мутантів':>8} {'А':>12} {'Б':>12} {'В':>12} {'Г':>12}")
    for k in ("ВІ", "ЗЛ", "ПО", "ЛО", "АК", None):
        rs = [r for r in rows if k is None or r["оператор"] == k]
        if not rs:
            continue
        line = f"{k or 'Разом':10} {len(rs):8}"
        for o in "АБВГ":
            c = sum(r[o] for r in rs)
            line += f" {c:4} ({100 * c / len(rs):4.1f} %)"
        print(line)
    print("\nВиявлені лише контрактами (не тестами А):")
    for r in rows:
        if not r["А"] and r["В"]:
            via = "постумова" if r["Б"] else "інваріант"
            print(f"  [{r['оператор']}] {r['клас']}.{r['метод']} (рядок {r['рядок']}): {r['мутація']} — {via}")
    print("\nВцілілі оракулом В (у дужках — доповнювальні перевірки, що їх виявили; «—» — вціліли й оракулом Г):")
    for r in rows:
        if not r["В"]:
            print(f"  [{r['оператор']}] {r['клас']}.{r['метод']} (рядок {r['рядок']}): {r['мутація']} "
                  f"({', '.join(r['Г_перевірки']) or '—'})")
    by_cls = collections.defaultdict(lambda: [0, 0, 0, 0, 0])
    for r in rows:
        b = by_cls[r["клас"]]
        b[0] += 1
        b[1] += r["А"]
        b[2] += r["Б"]
        b[3] += r["В"]
        b[4] += r["Г"]
    print("\nЗа класами (мутантів; виявлено А/Б/В/Г):")
    for k, (t, a, b, c, d) in sorted(by_cls.items(), key=lambda x: -x[1][0]):
        print(f"  {k:22} {t:4}  {a:4} {b:4} {c:4} {d:4}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(rows, ensure_ascii=False, indent=1),
                                                                 encoding="utf-8")


if __name__ == "__main__":
    main()

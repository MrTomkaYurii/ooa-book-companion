"""Завдання 8.3-6. Два нові рівні для consistency.py: двонапрямлені асоціації та «обмеження ↔ мутанти».

  python solutions/ch08/8.3/consistency_ext.py [код.py]   (типово — реалізація 8.2)

Рівень А (асоціації): асоціація моделі, обидва кінці якої є в коді, має (1) змінюватися узгоджено —
статично показано, які методи пишуть кожен кінець, і (2) лишатися симетричною після кожної системної
операції на всіх 101 перевірці.
Рівень М (мутанти): для кожного обмеження моделі — чи є мутант реалізації, якого саме воно виявляє.
"""
import ast
import collections
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P82, P83 = ROOT / "chapters/ch08/code/p82-uk", ROOT / "chapters/ch08/code/p83-uk"
for p in (P82, P83, ROOT / "chapters/ch07/code/p73-uk", ROOT / "tools"):
    sys.path.insert(0, str(p))
import checks  # noqa: E402
import consistency as base  # noqa: E402
import delivery  # noqa: E402
import extra_tests  # noqa: E402
import mutate  # noqa: E402
import run_cases  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
SOURCE = Path(sys.argv[1]) if len(sys.argv) > 1 else P82 / "delivery.py"
TEXT = SOURCE.read_text(encoding="utf-8")
INDEX = base.code_index(TEXT)


def attribute(cls, role):
    have = INDEX.get(cls, {"attrs": set()})["attrs"]
    return next((x for x in (base.snake(role), role) if x in have), None)


pairs = {}
for (cls, role), (index, _, _, target) in base.gc.MODEL.roles.items():
    pairs.setdefault(index, []).append((cls, role, target, attribute(cls, role)))
both = [ends for ends in pairs.values() if len(ends) == 2 and all(e[3] for e in ends)]
one = [ends for ends in pairs.values() if len(ends) == 2 and sum(bool(e[3]) for e in ends) == 1]


def writers(owner, name):
    """Методи, що присвоюють <щось>.name або викликають <щось>.name.append/remove; власника визначено за класом
    методу (self) або за іменем атрибута, якщо воно унікальне в коді."""
    unique = sum(name in c["attrs"] for c in INDEX.values()) == 1
    out = set()
    for cls in ast.parse(TEXT).body:
        if not isinstance(cls, ast.ClassDef):
            continue
        for function in cls.body:
            if not isinstance(function, ast.FunctionDef):
                continue
            for node in ast.walk(function):
                target = None
                if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):
                    target = node
                elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                        and node.func.attr in ("append", "remove") and isinstance(node.func.value, ast.Attribute):
                    target = node.func.value
                if target is None or target.attr != name:
                    continue
                own = isinstance(target.value, ast.Name) and target.value.id == "self"
                if (own and cls.name == owner) or (not own and unique):
                    out.add(f"{cls.name}.{function.name}")
    return out


print(f"=== {SOURCE.name}")
print(f"Рівень А. Асоціацій моделі {len(pairs)}: обидва кінці в коді — {len(both)}, лише один — {len(one)}")
for ends in both:
    (c1, r1, _, a1), (c2, r2, _, a2) = ends
    w1, w2 = writers(c1, a1), writers(c2, a2)
    lonely = sorted((w1 ^ w2) - {f"{c1}.__init__", f"{c2}.__init__"})
    print(f"   {c1}.{a1} ⇔ {c2}.{a2}")
    print(f"      пишуть перший: {', '.join(sorted(w1)) or '—'}; другий: {', '.join(sorted(w2)) or '—'}")
    if lonely:
        print(f"      метод змінює лише один кінець (перевірити виклики): {', '.join(lonely)}")


def values(value):
    return value if isinstance(value, list) else [] if value is None else [value]


def asymmetric(system):
    """Порушення симетрії за обʼєктами, досяжними з репозиторію й каталогу курʼєрів."""
    seen, queue = {}, list(system.репозиторій.замовлення) + list(system.курʼєри)
    while queue:
        obj = queue.pop()
        if id(obj) in seen:
            continue
        seen[id(obj)] = obj
        for ends in both:
            for cls, _, target, name in ends:
                if type(obj).__name__ == cls:
                    queue += [v for v in values(getattr(obj, name, None)) if type(v).__name__ == target]
    broken = set()
    for obj in seen.values():
        for ends in both:
            for (cls, _, target, name), (_, _, _, back) in (ends, ends[::-1]):
                if type(obj).__name__ != cls:
                    continue
                for other in values(getattr(obj, name, None)):
                    if values(getattr(other, back, None)).count(obj) != 1:
                        broken.add(f"{cls}.{name} → {target}.{back}")
    return broken


original_after = checks.після
violations, checked = collections.Counter(), [0]


def after_symmetry(system, name, arguments, before, result):
    checked[0] += 1
    for item in asymmetric(system):
        violations[item] += 1
    return original_after(system, name, arguments, before, result)


module = mutate.load(ast.parse(TEXT))
checks.після = after_symmetry
failed = run_cases.run_all(module, checks) + extra_tests.run_extra(module, checks)
checks.після = original_after
print(f"   симетрія після кожної системної операції: перевірено {checked[0]} разів, порушень "
      f"{sum(violations.values())} {dict(violations) or ''}; непройдених перевірок {len(failed)}")

# ---------------------------------------------------------------- рівень М
OPERATION = {"оформити_замовлення": "оформитиЗамовлення", "оплатити_замовлення": "оплатитиЗамовлення",
             "платіж_підтверджено": "платіжПідтверджено", "платіж_відхилено": "платіжВідхилено",
             "скасувати_неоплачене": "скасуватиНеоплачене", "прийняти_замовлення": "прийнятиЗамовлення",
             "прийняти_призначення": "прийнятиПризначення", "відхилити_призначення": "відхилитиПризначення",
             "позначити_готовим": "позначитиГотовим", "забрати_замовлення": "забратиЗамовлення",
             "підтвердити_доставку": "підтвердитиДоставку", "скасувати_замовлення": "скасуватиЗамовлення",
             "скасувати_оператором": "скасуватиОператором"}
CHECKS_TEXT = (P82 / "checks.py").read_text(encoding="utf-8")
constraints = {("pre", c.name, n) for c in base.gc.CONTRACTS for n, *_ in c.pre}
constraints |= {("post", c.name, n) for c in base.gc.CONTRACTS for n, *_ in c.post}
import re  # noqa: E402

invariants = set(re.findall(r"inv\s+([^\W\d][\wʼ]*)\s*:", base.OCL))
constraints |= {("inv", "", n) for n in invariants}
killers = collections.defaultdict(set)
refusals = [c for c in run_cases.CASES if c["вид"] == "відмова"]
CURRENT = [None]


def after_record(system, name, arguments, before, result):
    try:
        return original_after(system, name, arguments, before, result)
    except checks.ПорушенняКонтракту as error:
        for item in error.names:
            if item in invariants or item == "кратність":
                killers[("inv", "", item)].add(CURRENT[0])
            else:
                killers[("post", OPERATION[name], item)].add(CURRENT[0])
        raise


tree = ast.parse(TEXT)
count = len(mutate.mutation_points(tree))
checks.після = after_record
for i in range(count):
    mutant, *_ = mutate.apply(tree, i)
    module = mutate.load(mutant)
    CURRENT[0] = i
    checks.POST = checks.INV = True
    for case in run_cases.CASES:
        run_cases.run_case(module, checks, case)
    for test in extra_tests.TESTS:
        try:
            test(module, checks)
        except Exception:
            pass
    checks.POST = checks.INV = False          # передумови: тест відмови за самим очікуванням
    for case in refusals:
        if not run_cases.run_case(module, checks, case):
            for name in [case["очікування"]["відмова"]]:
                killers[("pre", case["виклик"][0], name)].add(i)
checks.після = original_after
checks.POST = checks.INV = False

print(f"Рівень М. Мутантів {count}; обмежень моделі {len(constraints)}")
for kind, title in (("pre", "передумови"), ("post", "постумови"), ("inv", "інваріанти")):
    group = sorted(c for c in constraints if c[0] == kind)
    alive = [c for c in group if not killers.get(c)]
    print(f"   {title}: {len(group)}, з мутантом, якого виявляють, — {len(group) - len(alive)} "
          f"({100 * (len(group) - len(alive)) / len(group):.0f} %); без жодного — {len(alive)}")
    for _, operation, name in alive:
        in_code = name in CHECKS_TEXT if kind != "pre" else name in TEXT
        print(f"      {operation + '.' if operation else ''}{name}" + ("" if in_code else "   ← НЕМАЄ в коді"))
extra_names = sorted(c[2] for c in killers if c not in constraints)
print(f"   спрацювали перевірки поза списком обмежень: {extra_names or 'немає'}")

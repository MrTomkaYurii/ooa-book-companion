"""Завдання 8.2-1 … 8.2-6.

  python solutions/ch08/8.2/tasks.py

Реалізація, перевірки, тести й мутаційний аналіз книги (chapters/ch08/code/p82-uk) не змінюються: мутанти
створює книжковий mutate.py, а нові перевірки й тести додаються тут обгортками над його модулями.
Мутаційна оцінка кожного оракула: А — лише очікування тестів; Б — плюс постумови; В — плюс інваріанти.
"""
import ast
import contextlib
import copy
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P82, P73 = ROOT / "chapters/ch08/code/p82-uk", ROOT / "chapters/ch07/code/p73-uk"
for p in (P82, P73, ROOT / "tools"):
    sys.path.insert(0, str(p))
import checks  # noqa: E402
import delivery  # noqa: E402
import extra_tests  # noqa: E402
import mutate  # noqa: E402
import run_cases  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
BOOK = {"постумови": checks.постумови, "інваріанти": checks.інваріанти, "знімок_до": checks.знімок_до,
        "run_case": run_cases.run_case, "tests": list(extra_tests.TESTS)}
TREE = ast.parse((P82 / "delivery.py").read_text(encoding="utf-8"))


@contextlib.contextmanager
def patched(**changes):
    """Тимчасово замінює функції checks; після виходу повертає книжкові."""
    for name, function in changes.items():
        setattr(checks, name, function)
    try:
        yield
    finally:
        for name in changes:
            setattr(checks, name, BOOK[name])


def key(kind, cls, fn, line, desc):
    return f"[{kind}] {cls}.{fn}:{line} {desc}"


def mutants():
    for i in range(len(mutate.mutation_points(TREE))):
        tree, kind, cls, fn, line, desc = mutate.apply(TREE, i)
        yield key(kind, cls, fn, line, desc), tree


MUTANTS = list(mutants())


def killed(post, inv, cases=None, extra=()):
    """Множина мутантів, виявлених тестами (і, за потреби, окремими доповнювальними перевірками extra)."""
    out = set()
    for name, tree in MUTANTS:
        module = mutate.load(tree)
        checks.POST, checks.INV = post, inv
        found = bool(run_cases.run_all(module, checks, cases if cases is not None else run_cases.CASES))
        if not found and extra:
            extra_tests.TESTS[:] = extra
            found = bool(extra_tests.run_extra(module, checks))
            extra_tests.TESTS[:] = BOOK["tests"]
        if found:
            out.add(name)
    checks.POST = checks.INV = False
    return out


BASE = {"А": killed(False, False), "Б": killed(True, False), "В": killed(True, True)}
ALL_EXTRA = killed(True, True, extra=BOOK["tests"])
n = len(MUTANTS)
print(f"Мутантів {n}; відтворення книги: " + ", ".join(f"{k} {len(v)}" for k, v in BASE.items())
      + f", Г {len(ALL_EXTRA)}")


def score(found):
    return f"{len(found)}/{n} = {100 * len(found) / n:.1f} %"


def without(test):
    return [t for t in BOOK["tests"] if t.__name__ != test]


# ============================================================ 1. Постумова Q6
print("===== Завдання 1. Q6 про плановий час")


def post_q6(імʼя, аргументи, до, р):
    out = BOOK["постумови"](імʼя, аргументи, до, р)
    if імʼя == "оформити_замовлення":
        created = checks.dt.datetime.fromisoformat(р.час_створення)
        planned = р.доставка.плановий_час if р.доставка else None
        if planned != (created + checks.dt.timedelta(minutes=45)).strftime("%Y-%m-%dT%H:%M"):
            out.append("Q6_плановийЧас")
    return out


checks.dt = __import__("datetime")
target = next(name for name, _ in MUTANTS if "константа 45 → 46" in name)
print(f"   мутант: {target}")
print(f"   без Q6: оракул Б виявляє його — {'так' if target in BASE['Б'] else 'ні'}")
with patched(постумови=post_q6):
    with_q6 = killed(True, False)
print(f"   з Q6: оракул Б виявляє — {'так' if target in with_q6 else 'ні'}; Б: {score(BASE['Б'])} → {score(with_q6)}")
print(f"   нові виявлені: {sorted(with_q6 - BASE['Б'])}")

# ============================================================ 2. Відмови оформлення
print("===== Завдання 2. Відмови оформлення й граничні знімки П4")
import model_validate as mv  # noqa: E402
from ocl_mini_uk import Ref  # noqa: E402

mv.OCL, mv.CT = mv.VERSIONS["v7"]
MODEL, CONTRACTS, _ = mv.load()
PLACE = next(c for c in CONTRACTS if c.name == "оформитиЗамовлення")
BASKETS = {  # назва: [(товар, кількість)]; т4 — «Вода» за 20 грн того самого продавця
    "порожній кошик": [], "товар іншого продавця": [("т1", 1), ("т3", 1)], "нульова кількість": [("т1", 2), ("т2", 0)],
    "сума менша за мінімальну": [("т2", 1)], "межа: на 1 грн менше": [("т1", 1), ("т4", 0.95)],
    "межа: рівно мінімальна (200)": [("т1", 1), ("т4", 1)], "межа: 45 × 5 = 225": [("т2", 5)],
    "один товар по 180 (нижче)": [("т1", 1)],
}
BASKETS["межа: 199 грн"] = [("т5", 1)]
del BASKETS["межа: на 1 грн менше"]


def model_verdict(basket):
    """Оракул — модель аналізу: перелік хибних передумов оформлення для такого кошика."""
    snapshot = copy.deepcopy(mv.SNAP0)
    for oid, price in (("т4", 20), ("т5", 199)):
        snapshot["обʼєкти"][oid] = {"клас": "Товар", "назва": oid, "ціна": mv.money(price)}
        snapshot["звʼязки"].append([oid, "продавець", "пр1"])
    world = mv.World(MODEL, snapshot, mv.CLOCK0, 5)
    args = {"клієнт": Ref("к1"), "продавець": Ref("пр1"),
            "позиції": [{"товар": Ref(t), "кількість": q} for t, q in basket],
            "адреса": {"місто": "Київ", "вулиця": "Січових Стрільців", "будинок": "21"}, "спосібОплати": "картка"}
    failed, _, notes = mv.step(world, PLACE, args)
    assert not notes, notes
    return failed


PLACING = [{"вид": "оформлення", "назва": name, "кошик": basket, "очікування": model_verdict(basket)}
           for name, basket in BASKETS.items()]
for case in PLACING:
    print(f"   {case['назва']:32} очікування моделі: {', '.join(case['очікування']) or 'успіх'}")


def run_case_extended(m, c_module, case):
    if case["вид"] != "оформлення":
        return BOOK["run_case"](m, c_module, case)
    try:
        obj = run_cases.catalog(m)
        for oid, price in (("т4", 20), ("т5", 199)):
            obj[oid] = m.Товар(oid, m.Гроші(price, "UAH"), obj["пр1"])
        system = m.Система([obj["кр1"], obj["кр2"]])
        items = [(obj[t], q) for t, q in case["кошик"]]
        try:
            order = system.виконати(system.оформлення.оформити_замовлення, obj["к1"], obj["пр1"], items,
                                    m.Адреса(**run_cases.ADDRESS), m.Спосіб("картка"))
        except m.ВідмоваОперації as refusal:
            return refusal.names == case["очікування"]
        return not case["очікування"] and order.статус.value == "створено" and order in system.репозиторій.замовлення
    except Exception:
        return False


run_cases.run_case = run_case_extended
assert not run_cases.run_all(delivery, checks, PLACING), "нові випадки мають проходити на правильній реалізації"
cases = run_cases.CASES + PLACING
after = killed(False, False, cases)
run_cases.run_case = BOOK["run_case"]
print(f"   оракул А: {score(BASE['А'])} → {score(after)} ({len(PLACING)} нових випадків)")
for name in sorted(after - BASE["А"]):
    print(f"      + {name}")

# ============================================================ 3. Контракт шлюзу
print("===== Завдання 3. Контракт шлюзу провайдера")


def snapshot_gateway(с, операція, аргументи):
    out = BOOK["знімок_до"](с, операція, аргументи)
    out["журнал"] = list(с.шлюз.журнал)
    return out


def post_gateway(імʼя, аргументи, до, р):
    out = BOOK["постумови"](імʼя, аргументи, до, р)
    order = next((x for x in аргументи if type(x).__name__ == "Замовлення"), None)
    if order is None:
        return out
    system = CURRENT[-1]
    new = system.шлюз.журнал[len(до["журнал"]):]
    refunds = [p for p in order.платежі[до["платежів"]:] if p.вид.value == "повернення"]
    expected = [("повернення", order.номер)] if refunds else []
    if імʼя == "оплатити_замовлення":
        expected = [("оплата", order.номер)]
    if new != expected:
        out.append("Ш_запитиДоПровайдера")
    if system.шлюз.журнал[:len(до["журнал"])] != до["журнал"]:
        out.append("Ш_журналНезмінний")
    return out


CURRENT = []


def snapshot_remember(с, операція, аргументи):
    CURRENT.append(с)
    return snapshot_gateway(с, операція, аргументи)


d5 = {name for name in ALL_EXTRA - BASE["В"]}
only_d5 = killed(True, True, extra=[t for t in BOOK["tests"] if t.__name__ == "д5"]) - BASE["В"]
with patched(знімок_до=snapshot_remember, постумови=post_gateway):
    checks.POST = checks.INV = True
    wrong = run_cases.run_all(delivery, checks)
    checks.POST = checks.INV = False
    assert not wrong, f"правильна реалізація не проходить контракт шлюзу: {wrong[:2]}"
    gateway_b = killed(True, False)
    gateway_v = killed(True, True)
    without_d5 = killed(True, True, extra=without("д5"))
print(f"   Б: {score(BASE['Б'])} → {score(gateway_b)}; В: {score(BASE['В'])} → {score(gateway_v)}")
print(f"   мутантів, які Д5 виявляє понад В: {len(only_d5)}; з них контракт шлюзу виявляє {len(only_d5 & gateway_v)}")
for name in sorted(only_d5 - gateway_v):
    print(f"      не виявляє контракт: {name}")
print(f"   оракул Г без Д5, з контрактом шлюзу: {score(without_d5)} (повний Г книги: {score(ALL_EXTRA)}); "
      f"втрачено проти Г: {len(ALL_EXTRA - without_d5)}")

# ============================================================ 4. Узгодженість асоціації
print("===== Завдання 4. Інваріант двонапрямленої асоціації Доставка — Курʼєр")


def invariants_link(замовлення, курʼєри):
    out = BOOK["інваріанти"](замовлення, курʼєри)
    deliveries = [z.доставка for z in замовлення if z.доставка is not None]
    forward = all(d.курʼєр is None or d.курʼєр.доставки.count(d) == 1 for d in deliveries)
    backward = all(d.курʼєр is k for k in курʼєри for d in k.доставки)
    if not (forward and backward):
        out = sorted(out + ["А1_узгодженість_курʼєр_доставка"])
    return out


assert not run_cases.run_all(delivery, checks)
with patched(інваріанти=invariants_link):
    linked = killed(True, True)
    linked_without_d4 = killed(True, True, extra=without("д4"))
only_d4 = killed(True, True, extra=[t for t in BOOK["tests"] if t.__name__ == "д4"]) - BASE["В"]
print(f"   В: {score(BASE['В'])} → {score(linked)}; нові: {sorted(linked - BASE['В']) or 'немає'}")
print(f"   мутантів, які Д4 виявляє понад В: {len(only_d4)}; з них інваріант на 94 перевірках: "
      f"{len(only_d4 & linked)}")
for name in sorted(only_d4):
    print(f"      {'інваріант' if name in linked else 'інші Д' if name in linked_without_d4 else 'ЛИШЕ Д4'}: {name}")

# ============================================================ 5. Оператор «інший обʼєкт»
print("===== Завдання 5. Оператор ОА: інший обʼєкт того самого класу")
SWAPPABLE = ("Курʼєр", "Клієнт", "Продавець", "Товар", "Замовлення", "Доставка", "Платіж", "ПозиціяЗамовлення")


def argument_points(tree):
    points = []
    for cls, function in mutate.in_scope(tree):
        for node in ast.walk(function):
            if isinstance(node, ast.Call):
                for i, argument in enumerate(node.args):
                    if isinstance(argument, (ast.Name, ast.Attribute)):
                        points.append((cls, function.name, node, i))
    return points


def load_swapping(tree):
    """Модуль мутанта з реєстром обʼєктів: __інший__(x) повертає інший обʼєкт того самого класу, якщо він є."""
    module = mutate.load(tree)
    registry, hits = [], [0]
    for name in SWAPPABLE:
        cls = module.__dict__[name]
        original = cls.__init__

        def init(self, *a, __original=original, **k):
            __original(self, *a, **k)
            registry.append(self)

        cls.__init__ = init

    def other(value):
        for candidate in reversed(registry):
            if type(candidate) is type(value) and candidate is not value:
                hits[0] += 1
                return candidate
        return value

    module.__dict__["__інший__"] = other
    return module, registry, hits


def swapped(index):
    tree = copy.deepcopy(TREE)
    cls, fn, call, i = argument_points(tree)[index]
    description = f"[ОА] {cls}.{fn}:{call.lineno} «{ast.unparse(call)[:60]}», аргумент {i + 1}"
    call.args[i] = ast.Call(ast.Name("__інший__", ast.Load()), [call.args[i]], [])
    ast.fix_missing_locations(tree)
    return description, tree


rows = []
for index in range(len(argument_points(TREE))):
    description, tree = swapped(index)
    module, registry, hits = load_swapping(tree)
    verdict = {}
    for label, post, inv in (("А", False, False), ("В", True, True)):
        checks.POST, checks.INV = post, inv
        failed = False
        for case in run_cases.CASES:
            registry.clear()
            if not run_cases.run_case(module, checks, case):
                failed = True
                break
        verdict[label] = failed
    registry.clear()
    extra = []
    if not verdict["В"]:
        checks.POST = checks.INV = True
        for test in BOOK["tests"]:
            registry.clear()
            try:
                ok = test(module, checks)
            except Exception:
                ok = False
            if not ok:
                extra.append(test.__name__)
    rows.append((description, hits[0] > 0, verdict["А"], verdict["В"], extra))
checks.POST = checks.INV = False
active = [r for r in rows if r[1]]
print(f"   точок: {len(rows)}; підміна хоч раз відбулася: {len(active)} (решта аргументів — не обʼєкти або іншого "
      "обʼєкта того самого класу під час тестів немає)")
print(f"   серед спрацьованих: А виявляє {sum(r[2] for r in active)}, В — {sum(r[3] for r in active)}, "
      f"з Д1–Д7 — {sum(r[3] or bool(r[4]) for r in active)}")
for description, _, _, v, extra in active:
    if not v:
        print(f"      вцілів у В ({', '.join(extra) or 'і в Г'}): {description}")
silent = [r for r in rows if not r[1]]
print(f"   НЕ спрацювали жодного разу на 94 перевірках: {len(silent)}")
only_one = [d for d, *_ in silent if "аргументи" not in d and ("(self, продавець" in d or "позиції, адреса" in d)]
print(f"      серед них виклики, куди передаються клієнт, продавець і адреса: {len(only_one)} — у тестах клієнт і адреса лише одні")

# ============================================================ 6. Час інваріантів
print("===== Завдання 6. Час 94 перевірок залежно від розміру репозиторію")
original_system, original_execute = delivery.Система.__init__, delivery.Система.виконати
SPENT = [0.0]


def timed_execute(self, *args):
    start = time.perf_counter()
    try:
        return original_execute(self, *args)
    finally:
        SPENT[0] += time.perf_counter() - start


def with_background(size):
    def init(self, курʼєри, годинник=None):
        original_system(self, курʼєри, годинник)
        uah = delivery.Гроші
        seller = delivery.Продавець("Фоновий", uah(1, "UAH"))
        client = delivery.Клієнт("Фоновий")
        goods = delivery.Товар("Фон", uah(10, "UAH"), seller)
        numbers = delivery.ГенераторНомерів()
        numbers.лічильник_номерів = numbers.лічильник_кодів = 100
        for _ in range(size):
            order = delivery.Замовлення(client, seller, delivery.Спосіб.картка, delivery.Годинник(), numbers)
            order.додати_позицію(goods, 1)
            order.призначити_доставку(delivery.Адреса("Київ", "Фонова", "1"))
            self.репозиторій.замовлення.append(order)
    return init


def measure(size, inv, repeats):
    """Сумарний час усередині Система.виконати (операція + перевірки), медіана."""
    delivery.Система.__init__, delivery.Система.виконати = with_background(size), timed_execute
    checks.POST, checks.INV = True, inv
    cases = [c for c in run_cases.CASES if c["вид"] != "порушення"]
    samples = []
    for _ in range(repeats):
        SPENT[0] = 0.0
        failed = run_cases.run_all(delivery, checks, cases)
        samples.append(SPENT[0])
    delivery.Система.__init__, delivery.Система.виконати = original_system, original_execute
    operations = sum(len(c["шлях"]) + 1 for c in cases)
    return statistics.median(samples), operations, len(failed), len(cases)


print(f"   {'замовлень':>9} {'без інваріантів, мс':>20} {'з інваріантами, мс':>19} {'у скільки разів':>16} "
      f"{'на операцію з інв., мс':>23}")
for size in (10, 100, 1000):
    repeats = 5 if size < 1000 else 3
    off, operations, failed_off, count = measure(size, False, repeats)
    on, _, failed_on, _ = measure(size, True, repeats)
    print(f"   {size:>9} {1000 * off:>20.2f} {1000 * on:>19.1f} {on / off:>16.0f} {1000 * on / operations:>23.3f}"
          + (f"   (не пройдено: {failed_off}/{failed_on} з {count})" if failed_off or failed_on else ""))
checks.POST = checks.INV = False
print(f"   перевірок із викликами операцій: {count}; викликів виконати: {operations}; постумови ввімкнено в обох стовпцях")

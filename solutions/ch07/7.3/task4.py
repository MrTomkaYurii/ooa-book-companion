"""Завдання 7.3-4. Адаптер: виконує сценарії order_lifecycle.feature на order_impl.Order.

  python solutions/ch07/7.3/task4.py

Беруться всі сценарії, у кроці «Коли» яких — одна з трьох реалізованих операцій. Передісторію («Дано»,
«І виконано …») адаптер не відтворює: стан задається прямо за рядком «І стан: …». Платежі в «Тоді»
порівнюються за видами й сумами, як у mv.abstract (валюта в абстракцію не входить).
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")
from order_impl import Courier, Order, Payment, Refusal, Violation  # noqa: E402

FEATURE = ROOT / "chapters/ch07/code/p73-uk/generated/order_lifecycle.feature"
OPERATIONS = {"прийнятиЗамовлення": "accept", "прийнятиПризначення": "assign", "скасуватиОператором": "cancel_by_operator"}
PATTERNS = {"немає": [], "оплата": [("оплата", 225)], "оплата+повернення": [("оплата", 225), ("повернення", 225)]}
STATE = re.compile(r"статус «(.+?)», оплата «(.+?)», курʼєр (призначений|не призначений), "
                   r"фактичний час (зафіксовано|відсутній), платежі «(.+?)»")


def parse(path):
    scenarios = []
    for line in path.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if text.startswith("Сценарій:"):
            scenarios.append({"id": text.split()[1], "history": []})
        elif not scenarios:
            continue
        elif text.startswith("І виконано"):
            scenarios[-1]["history"].append(text)
        elif text.startswith("І стан:"):
            scenarios[-1]["given"] = STATE.search(text).groups()
        elif text.startswith("Коли виконується"):
            m = re.match(r"Коли виконується (\S+)(?: \((.*)\))?", text)
            scenarios[-1]["operation"], scenarios[-1]["args"] = m.group(1), m.group(2) or ""
        elif text.startswith("Тоді стан:"):
            scenarios[-1]["then"] = STATE.search(text).groups()
        elif text.startswith("Тоді система відмовляє"):
            scenarios[-1]["refusal"] = text.split()[-1]
    return [s for s in scenarios if s["operation"] in OPERATIONS]


def build(scenario, assertions, defect, extra):
    status, method, courier, actual, payments = scenario["given"]
    couriers = {name: Courier(name) for name in ("кр1", "кр2")}
    order = Order(method, status, assertions, defect, extra)
    if courier == "призначений":
        chosen = re.findall(r"прийнятиПризначення \(курʼєр = @(кр\d)\)", " ".join(scenario["history"]))
        order.delivery.assign(couriers[chosen[-1] if chosen else "кр1"])
    if actual == "зафіксовано":
        order.delivery.actual = order.created + 30
    order.payments = [Payment(kind, amount, "UAH", order.created + 10) for kind, amount in PATTERNS[payments]]
    return order, couriers


def observe(order):
    pays = sorted((p.kind, p.amount) for p in order.payments)
    name = next((n for n, items in PATTERNS.items() if sorted(items) == pays), str(pays))
    return (order.status, order.method, "призначений" if order.delivery.courier else "не призначений",
            "зафіксовано" if order.delivery.actual is not None else "відсутній", name)


def execute(scenario, assertions, defect=None, extra=False):
    """None — сценарій пройшов; інакше причина провалу: («сценарій» | «твердження», опис)."""
    order, couriers = build(scenario, assertions, defect, extra)
    before = order.state()
    args = []
    if scenario["operation"] == "прийнятиПризначення":
        args = [couriers[re.search(r"@(кр\d)", scenario["args"]).group(1)]]
    elif scenario["operation"] == "скасуватиОператором":
        reason = scenario["args"].split("=", 1)[1].strip()
        args = ["" if reason == "«»" else reason]
    try:
        getattr(order, OPERATIONS[scenario["operation"]])(*args)
    except Refusal as refusal:
        if scenario.get("refusal") != str(refusal):
            return "сценарій", f"неочікувана відмова {refusal}"
        return None if order.state() == before else ("сценарій", "відмова змінила стан")
    except Violation as violation:
        return "твердження", str(violation)
    if "refusal" in scenario:
        return "сценарій", f"очікувалася відмова {scenario['refusal']}"
    return None if observe(order) == scenario["then"] else ("сценарій", f"стан {observe(order)}")


scenarios = parse(FEATURE)
kinds = {"переходів": sum("then" in s for s in scenarios), "відмов": sum("refusal" in s for s in scenarios)}
print(f"сценаріїв для трьох операцій: {len(scenarios)} ({', '.join(f'{k} {v}' for k, v in kinds.items())})")
failures = [(s["id"], r) for s in scenarios if (r := execute(s, True))]
print(f"правильна реалізація: провалів {len(failures)}")
for item in failures:
    print("  ", item)
for defect, title in (("В1", "побічна зміна: адресу доставки замінено адресою продавця"),
                      ("В2", "момент часу: платіж-повернення без часу"),
                      ("В3", "валюта: повернення в EUR"),
                      ("В3а", "сума: повернення на 1 грн менше (приклад із табл. 7.26)")):
    print(f"== {defect} — {title}")
    for assertions, extra, label in ((False, False, "лише сценарії (твердження вимкнено)"),
                                     (True, False, "твердження + сценарії"),
                                     (True, True, "те саме + Платіж.час і В7")):
        results = [r for s in scenarios if (r := execute(s, assertions, defect, extra))]
        reasons = sorted({f"{kind}: {text}" for kind, text in results})
        print(f"   {label:38} провалено сценаріїв {len(results):2}" + (f"  → {reasons[0][:150]}" if reasons else ""))

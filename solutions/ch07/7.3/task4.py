"""Exercise 7.3-4. An adapter: executes the scenarios of order_lifecycle.feature on order_impl.Order.

  python solutions/ch07/7.3/task4.py

All scenarios whose "When" step is one of the three implemented operations are taken. The adapter does not
replay the background ("Given", "And … has been performed"): the state is set directly from the line
"And state: …". The payments in "Then" are compared by kinds and amounts, as in mv.abstract (the currency is
not part of the abstraction).
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")
from order_impl import Courier, Order, Payment, Refusal, Violation  # noqa: E402

FEATURE = ROOT / "chapters/ch07/code/p73/generated/order_lifecycle.feature"
OPERATIONS = {"acceptOrder": "accept", "acceptAssignment": "assign", "cancelByOperator": "cancel_by_operator"}
PATTERNS = {"none": [], "payment": [("payment", 225)], "payment+refund": [("payment", 225), ("refund", 225)]}
STATE = re.compile(r'status "(.+?)", payment "(.+?)", (courier assigned|no courier assigned), '
                   r'(actual time recorded|no actual time), payments "(.+?)"')


def parse(path):
    scenarios = []
    for line in path.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if text.startswith("Scenario:"):
            scenarios.append({"id": text.split()[1], "history": []})
        elif not scenarios:
            continue
        elif text.startswith("And state:"):
            scenarios[-1]["given"] = STATE.search(text).groups()
        elif text.startswith("And") and text.endswith("has been performed"):
            scenarios[-1]["history"].append(text)
        elif text.startswith("When "):
            m = re.match(r"When (\S+)(?: \((.*)\))? is performed", text)
            scenarios[-1]["operation"], scenarios[-1]["args"] = m.group(1), m.group(2) or ""
        elif text.startswith("Then state:"):
            scenarios[-1]["then"] = STATE.search(text).groups()
        elif text.startswith("Then the system refuses"):
            scenarios[-1]["refusal"] = text.split()[-3]
    return [s for s in scenarios if s["operation"] in OPERATIONS]


def build(scenario, assertions, defect, extra):
    status, method, courier, actual, payments = scenario["given"]
    couriers = {name: Courier(name) for name in ("cr1", "cr2")}
    order = Order(method, status, assertions, defect, extra)
    if courier == "courier assigned":
        chosen = re.findall(r"acceptAssignment \(courier = @(cr\d)\)", " ".join(scenario["history"]))
        order.delivery.assign(couriers[chosen[-1] if chosen else "cr1"])
    if actual == "actual time recorded":
        order.delivery.actual = order.created + 30
    order.payments = [Payment(kind, amount, "UAH", order.created + 10) for kind, amount in PATTERNS[payments]]
    return order, couriers


def observe(order):
    pays = sorted((p.kind, p.amount) for p in order.payments)
    name = next((n for n, items in PATTERNS.items() if sorted(items) == pays), str(pays))
    return (order.status, order.method, "courier assigned" if order.delivery.courier else "no courier assigned",
            "actual time recorded" if order.delivery.actual is not None else "no actual time", name)


def execute(scenario, assertions, defect=None, extra=False):
    """None — the scenario passed; otherwise the reason of failure: ("scenario" | "assertion", description)."""
    order, couriers = build(scenario, assertions, defect, extra)
    before = order.state()
    args = []
    if scenario["operation"] == "acceptAssignment":
        args = [couriers[re.search(r"@(cr\d)", scenario["args"]).group(1)]]
    elif scenario["operation"] == "cancelByOperator":
        reason = scenario["args"].split("=", 1)[1].strip()
        args = ["" if reason in ("«»", '""') else reason]
    try:
        getattr(order, OPERATIONS[scenario["operation"]])(*args)
    except Refusal as refusal:
        if scenario.get("refusal") != str(refusal):
            return "scenario", f"unexpected refusal {refusal}"
        return None if order.state() == before else ("scenario", "the refusal changed the state")
    except Violation as violation:
        return "assertion", str(violation)
    if "refusal" in scenario:
        return "scenario", f"a refusal {scenario['refusal']} was expected"
    return None if observe(order) == scenario["then"] else ("scenario", f"state {observe(order)}")


scenarios = parse(FEATURE)
kinds = {"transitions": sum("then" in s for s in scenarios), "refusals": sum("refusal" in s for s in scenarios)}
print(f"scenarios for the three operations: {len(scenarios)} ({', '.join(f'{k} {v}' for k, v in kinds.items())})")
failures = [(s["id"], r) for s in scenarios if (r := execute(s, True))]
print(f"correct implementation: failures {len(failures)}")
for item in failures:
    print("  ", item)
for defect, title in (("F1", "side effect: the delivery address is replaced by the merchant address"),
                      ("F2", "point in time: a refund payment without time"),
                      ("F3", "currency: the refund is in EUR"),
                      ("F3a", "amount: the refund is 1 UAH less (the example of table 7.26)")):
    print(f"== {defect} — {title}")
    for assertions, extra, label in ((False, False, "scenarios only (assertions off)"),
                                     (True, False, "assertions + scenarios"),
                                     (True, True, "the same + Payment.time and B7")):
        results = [r for s in scenarios if (r := execute(s, assertions, defect, extra))]
        reasons = sorted({f"{kind}: {text}" for kind, text in results})
        print(f"   {label:38} scenarios failed {len(results):2}" + (f"  → {reasons[0][:150]}" if reasons else ""))

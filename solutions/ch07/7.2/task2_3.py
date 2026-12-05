"""Exercises 7.2-2 (a clock in the model) and 7.2-3 (the query operation paid()).

  python solutions/ch07/7.2/task2_3.py   (a few minutes: three full mutation analyses)
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit import HERE, P72, analyse, cs, summary  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
CT, OCL = P72 / "contracts_v5.ct", P72 / "delivery_v6.ocl"


def sub(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def write(path, text):
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def verdicts(rows):
    return {(kind, op, text): bool(rules) for kind, op, _, text, rules in rows}


def show(title, base, rows):
    line, alive = summary(rows)
    print(f"{title}: findings in the original version {len(base)}; {line}")
    for kind, op, _, text, _ in alive:
        print(f"   survived: {kind} {op}: {text}")


base0, rows0 = analyse(CT, OCL)
show("Version 5 (reproducing the result of the book)", base0, rows0)

# ---------------- exercise 2
folder = HERE / "clock"
folder.mkdir(exist_ok=True)
model = write(folder / "domain_clock.puml", sub(cs.MODEL.read_text(encoding="utf-8"), "@enduml",
                                                "class System {\n  currentTime : DateTime\n}\n@enduml"))
snapshot = json.loads((P72 / "snapshot_typed.json").read_text(encoding="utf-8"))
snapshot["objects"]["sys"] = {"class": "System", "currentTime": {"value": "2026-11-28T12:00"}}
write(folder / "snapshot_typed.json", json.dumps(snapshot, ensure_ascii=False, indent=1) + "\n")
scenarios = [shutil.copy(p, folder / p.name) for p in cs.SCEN]
Q6 = ("  post Q6_creationMoment: result.createdAt.value = "
      "System.allInstances()->any(x | true).currentTime.value\n")
anchor = "  post Q5_links: result.customer = customer and result.merchant = merchant and customer.order->includes(result)\n"
ct_clock = write(folder / "contracts_clock.ct", sub(CT.read_text(encoding="utf-8"), anchor, anchor + Q6))
base, rows = analyse(ct_clock, OCL, model=model, scenarios=scenarios)
print("===== Exercise 2")
show("with the clock and Q6", base, rows)
for kind, op, _, text, rules in rows:
    if op == "placeOrder" and "inMinutes(-120)" in text:
        print(f"   mutant \"{text}\" → {', '.join(sorted(rules)) or 'SURVIVED'}")
print("   changed: model +1 class (1 attribute); snapshot +1 object; contracts 1 (+1 line); "
      f"scenario files 0 of {len(scenarios)}")

# ---------------- exercise 3
QUERY = """context Order::paid() : Real
body: self.payments->select(p | p.kind = PaymentKind::payment)->collect(p | p.amount.total)->sum()
    - self.payments->select(p | p.kind = PaymentKind::refund)->collect(p | p.amount.total)->sum()

"""
text = OCL.read_text(encoding="utf-8")


def replace_invariant(text, name, body):
    start = text.index(f"inv {name}:")
    ends = [i for i in (text.find(m, start + 5) for m in ("\ninv ", "\ncontext ", "\n--", "\n\n")) if i > 0]
    return text[:start] + f"inv {name}:\n    {body}" + text[min(ends):]


for name, body in (
        ("P1_refundNotAbovePayment", "self.paid() >= 0"),
        ("P2_cancelledWithoutCharge", "self.status = OrderStatus::cancelled implies self.paid() = 0"),
        ("G5_onlinePaidInFull", "(self.paymentMethod <> PaymentMethod::cash and self.status <> "
         "OrderStatus::created\n      and self.status <> OrderStatus::cancelled)\n"
         "      implies self.paid() = self.totalValue"),
        ("G6_cashAfterHandover", "(self.paymentMethod = PaymentMethod::cash and self.status = "
         "OrderStatus::delivered)\n      implies self.paid() = self.totalValue")):
    text = replace_invariant(text, name, body)
ocl_query = write(HERE / "delivery_v6_query.ocl", sub(text, "context Order::status", QUERY + "context Order::status"))
base, rows = analyse(CT, ocl_query)
print("===== Exercise 3")
show("P1, P2, G5, G6 through paid()", base, rows)
before = {(k, o, t): r for k, o, _, t, r in rows0}
after = {(k, o, t): r for k, o, _, t, r in rows}
print(f"   mutants with a different verdict: {sum(bool(before[k]) != bool(after[k]) for k in before)}; "
      f"with a different set of rules: {sum(before[k] != after[k] for k in before)}")
for key in before:
    if before[key] != after[key]:
        print(f"   {key}: was {sorted(before[key])}, became {sorted(after[key])}")

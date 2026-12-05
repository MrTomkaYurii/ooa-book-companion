"""Exercise 7.2-1. The mutation operator "change the status of ANOTHER order".

  python solutions/ch07/7.2/task1.py

First on scenario s7, as the exercise demands. Since s7 only places orders, each of scenarios s1–s6 is then
extended with a second order that stays "created" all the time (folder two_orders/).
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit import HERE, P72, analyse, cs, run  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
CT, OCL = P72 / "contracts_v5.ct", P72 / "delivery_v6.ocl"
S7 = P72 / "s7_two_orders.json"
VALUES = ("cancelled", "paid", "delivered")
POST = ("  post Qi_otherOrdersUnchanged: Order.allInstances()->reject(x | x.oclIsNew() or x = {var})"
        "->forAll(x | x.status = x.status@pre)")


def operations_with_effect(lines):
    out = {}
    for op, a, b, text in cs.effect_actions(lines):
        lo, hi = out.get(op, (a, b))
        out[op] = (min(lo, a), max(hi, b))
    return out


def variable(lines, op):
    signature = next(x for x in lines if x.startswith(f"operation {op}("))
    return "order" if "order :" in signature else "o"


def other_status_mutants(lines):
    out = []
    for op, (lo, hi) in operations_with_effect(lines).items():
        var = variable(lines, op)
        at = hi if lines[hi].strip().startswith("result") else hi + 1
        for value in VALUES:
            extra = [f"    for other in Order.allInstances()->reject(x | x = {var}):",
                     f"      set other.status := OrderStatus::{value}"]
            out.append(("OS", op, at + 1, f"other status → {value}", lines[:at] + extra + lines[at:]))
    return out


def with_postcondition(lines):
    out, op = [], None
    effects = operations_with_effect(lines)
    for line in lines:
        if line.startswith("operation "):
            op = line.split()[1].split("(")[0]
        if line == "end" and op in effects:
            out.append(POST.format(var="result" if variable(lines, op) == "o" else "order"))
        out.append(line)
        if line == "end":
            op = None
    return out


def two_order_scenarios():
    folder = HERE / "two_orders"
    folder.mkdir(exist_ok=True)
    shutil.copy(P72 / "snapshot_typed.json", folder / "snapshot_typed.json")
    second = json.loads(S7.read_text(encoding="utf-8"))["segments"][1]
    second = json.loads(json.dumps(second))
    second["steps"][0]["as"] = "other"
    paths = []
    for source in sorted(P72.glob("s[1-6]_*.json")):
        data = json.loads(source.read_text(encoding="utf-8"))
        data["segments"].insert(1, second)     # after the main one: otherwise the pickup codes shift
        data["title"] += " (+ an unrelated order)"
        target = folder / source.name
        target.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        paths.append(target)
    return paths


def report(title, rows):
    print(f"== {title}: mutants {len(rows)}, detected {sum(bool(r[4]) for r in rows)}")
    for _, op, _, text, rules in rows:
        print(f"   {op:22} {text:24} → {', '.join(sorted(rules)) or 'SURVIVED'}")


lines = CT.read_text(encoding="utf-8").split("\n")
strong = HERE / "contracts_v5_other_orders.ct"
strong.write_text("\n".join(with_postcondition(lines)), encoding="utf-8", newline="\n")
mutants = other_status_mutants(lines)

base, rows = analyse(CT, OCL, mutants=mutants, scenarios=[S7])
print(f"original version on s7: findings {len(base)}")
report("scenario s7", [r for r in rows if r[1] == "placeOrder"])
print("   the other operations are not executed in s7, so their mutants are undetectable by definition: "
      f"{sum(bool(r[4]) for r in rows if r[1] != 'placeOrder')} detected of "
      f"{sum(r[1] != 'placeOrder' for r in rows)}")

two = two_order_scenarios() + [S7]
base, rows = analyse(CT, OCL, mutants=mutants, scenarios=two)
print(f"original version on s1–s6 with an unrelated order + s7: findings {len(base)}")
report("contracts v5", rows)

strong_lines = strong.read_text(encoding="utf-8").split("\n")
base2 = run(strong, OCL, scenarios=two)
base2, rows2 = analyse(strong, OCL, mutants=other_status_mutants(strong_lines), scenarios=two)
print(f"version with the postcondition: findings {len(base2)}")
report("contracts v5 + postcondition Qi", rows2)
only = sum("CO5" in r[4] for r in rows2)
print(f"the postcondition (CO5) fired on {only} of {len(rows2)}")

# verbosity: how many "Class.property" pairs postconditions would have to list instead of the frame
sys.path.insert(0, str(Path(cs.ROOT) / "tools"))
from ssd_check import Model, parse_contracts, parse_domain  # noqa: E402

domain = parse_domain(cs.MODEL)
roles, contracts, _ = parse_contracts(CT)
model = Model(domain, roles)
features = {f"{c}.{a}" for c, attrs in domain["classes"].items() if c not in domain["datatypes"]
            for a, x in attrs.items() if not x["derived"]} | {f"{c}.{r}" for c, r in model.roles}
framed = [c for c in contracts if c.changes and c.changes != "none"]
missing = sum(len(features - {s.strip() for s in c.changes.split(",")}) for c in framed)
items = sum(len(c.changes.split(",")) for c in framed)
print(f"== verbosity: properties and association ends {len(features)}; operations with a frame {len(framed)}; "
      f"elements in the frames {items}; invariance postconditions instead of them — {missing}")

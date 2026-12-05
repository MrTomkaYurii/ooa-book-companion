"""Завдання 7.2-1. Оператор мутації «змінити статус ІНШОГО замовлення».

  python solutions/ch07/7.2/task1.py

Спершу — на сценарії с7, як вимагає завдання. Оскільки с7 виконує лише оформлення, далі кожен із
сценаріїв с1–с6 доповнюється другим замовленням, яке весь час лишається «створеним» (тека two_orders/).
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit import HERE, P72, analyse, cs, run  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
CT, OCL = P72 / "contracts_v5.ct", P72 / "delivery_v6.ocl"
S7 = P72 / "с7_два_замовлення.json"
VALUES = ("скасовано", "оплачено", "доставлено")
POST = ("  post Qі_іншіЗамовленняНезмінні: Замовлення.allInstances()->reject(о | о.oclIsNew() or о = {var})"
        "->forAll(о | о.статус = о.статус@pre)")


def operations_with_effect(lines):
    out = {}
    for op, a, b, text in cs.effect_actions(lines):
        lo, hi = out.get(op, (a, b))
        out[op] = (min(lo, a), max(hi, b))
    return out


def variable(lines, op):
    signature = next(x for x in lines if x.startswith(f"операція {op}("))
    return "замовлення" if "замовлення :" in signature else "з"


def other_status_mutants(lines):
    out = []
    for op, (lo, hi) in operations_with_effect(lines).items():
        var = variable(lines, op)
        at = hi if lines[hi].strip().startswith("результат") else hi + 1
        for value in VALUES:
            extra = [f"    для і in Замовлення.allInstances()->reject(х | х = {var}):",
                     f"      встановити і.статус := СтатусЗамовлення::{value}"]
            out.append(("СІ", op, at + 1, f"статус інших → {value}", lines[:at] + extra + lines[at:]))
    return out


def with_postcondition(lines):
    out, op = [], None
    effects = operations_with_effect(lines)
    for line in lines:
        if line.startswith("операція "):
            op = line.split()[1].split("(")[0]
        if line == "кінець" and op in effects:
            out.append(POST.format(var="result" if variable(lines, op) == "з" else "замовлення"))
        out.append(line)
        if line == "кінець":
            op = None
    return out


def two_order_scenarios():
    folder = HERE / "two_orders"
    folder.mkdir(exist_ok=True)
    shutil.copy(P72 / "snapshot_typed.json", folder / "snapshot_typed.json")
    second = json.loads(S7.read_text(encoding="utf-8"))["сегменти"][1]
    second = json.loads(json.dumps(second))
    second["кроки"][0]["як"] = "інше"
    paths = []
    for source in sorted(P72.glob("с[1-6]_*.json")):
        data = json.loads(source.read_text(encoding="utf-8"))
        data["сегменти"].insert(1, second)      # після основного: інакше зсуваються коди отримання
        data["назва"] += " (+ стороннє замовлення)"
        target = folder / source.name
        target.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        paths.append(target)
    return paths


def report(title, rows):
    print(f"== {title}: мутантів {len(rows)}, виявлено {sum(bool(r[4]) for r in rows)}")
    for _, op, _, text, rules in rows:
        print(f"   {op:22} {text:24} → {', '.join(sorted(rules)) or 'ВИЖИВ'}")


lines = CT.read_text(encoding="utf-8").split("\n")
strong = HERE / "contracts_v5_other_orders.ct"
strong.write_text("\n".join(with_postcondition(lines)), encoding="utf-8", newline="\n")
mutants = other_status_mutants(lines)

base, rows = analyse(CT, OCL, mutants=mutants, scenarios=[S7])
print(f"вихідна версія на с7: зауважень {len(base)}")
report("сценарій с7", [r for r in rows if r[1] == "оформитиЗамовлення"])
print("   решта операцій у с7 не виконуються, тож їхні мутанти невиявні за визначенням: "
      f"{sum(bool(r[4]) for r in rows if r[1] != 'оформитиЗамовлення')} виявлено з "
      f"{sum(r[1] != 'оформитиЗамовлення' for r in rows)}")

two = two_order_scenarios() + [S7]
base, rows = analyse(CT, OCL, mutants=mutants, scenarios=two)
print(f"вихідна версія на с1–с6 зі стороннім замовленням + с7: зауважень {len(base)}")
report("контракти v5", rows)

strong_lines = strong.read_text(encoding="utf-8").split("\n")
base2 = run(strong, OCL, scenarios=two)
base2, rows2 = analyse(strong, OCL, mutants=other_status_mutants(strong_lines), scenarios=two)
print(f"версія з постумовою: зауважень {len(base2)}")
report("контракти v5 + постумова Qі", rows2)
only = sum("КО5" in r[4] for r in rows2)
print(f"постумова (КО5) спрацювала на {only} з {len(rows2)}")

# громіздкість: скільки пар «клас.властивість» треба було б перелічити постумовами замість рамки
sys.path.insert(0, str(Path(cs.ROOT) / "tools"))
from ssd_check_uk import Model, parse_contracts, parse_domain  # noqa: E402

domain = parse_domain(cs.MODEL)
roles, contracts, _ = parse_contracts(CT)
model = Model(domain, roles)
features = {f"{c}.{a}" for c, attrs in domain["classes"].items() if c not in domain["datatypes"]
            for a, x in attrs.items() if not x["derived"]} | {f"{c}.{r}" for c, r in model.roles}
framed = [c for c in contracts if c.changes and c.changes != "немає"]
missing = sum(len(features - {s.strip() for s in c.changes.split(",")}) for c in framed)
items = sum(len(c.changes.split(",")) for c in framed)
print(f"== громіздкість: властивостей і кінців асоціацій {len(features)}; операцій з рамкою {len(framed)}; "
      f"у рамках {items} елементів; постумов незмінності замість них — {missing}")

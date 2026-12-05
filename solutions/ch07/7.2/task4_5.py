"""Exercises 7.2-4 (a matrix that accounts for associations) and 7.2-5 (the operation changeDeliveryAddress).

  python solutions/ch07/7.2/task4_5.py   (after task2_3.py)

The matrix: reads() is taken from chapters/ch07/code/p72/inv_matrix.py unchanged.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ssd_ext  # noqa: E402,F401  — before importing inv_matrix, so that load_ocl also reads query operations
from kit import HERE, P72, analyse, cs, run, summary  # noqa: E402
import inv_matrix  # noqa: E402
from ssd_check import Model, load_ocl, parse_contracts, parse_domain  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
CT, OCL = P72 / "contracts_v5.ct", P72 / "delivery_v6.ocl"


def matrix(ct, ocl, both_ends):
    """The same rule as in inv_matrix.main(); with both_ends both ends of an association are one property."""
    domain = parse_domain(cs.MODEL)
    roles, contracts, _ = parse_contracts(ct)
    model = Model(domain, roles)
    load_ocl(ocl, model)

    def canon(name):
        key = tuple(name.split(".", 1))
        return f"association{model.roles[key][0]}" if both_ends and key in model.roles else name

    invs = [(c, n, inv_matrix.reads(model, c, ast)) for c, n, ast, _ in model.invs if c not in domain["datatypes"]]
    target = {f"{c}.{r}": t for (c, r), (_, _, _, t) in model.roles.items()}
    cells = {}
    for op in (c for c in contracts if c.changes and c.changes != "none"):
        frame = {s.strip() for s in op.changes.split(",")}
        framed = {canon(f): f for f in frame if "." in f}
        for cls, name, reads in invs:
            hit = sorted(f"{framed[canon(r)]} → reads {r}" for r in reads if canon(r) in framed)
            hit += [f"+{x}" for x in frame if "." not in x and (
                cls == x or any(f.startswith(x + ".") for f in reads) or any(target.get(f) == x for f in reads))]
            if hit:
                cells[(op.name, name)] = hit
    operations = [c.name for c in contracts if c.changes and c.changes != "none"]
    return cells, operations, len(invs)


print("===== Exercise 4")
old, operations, count = matrix(CT, OCL, False)
new, _, _ = matrix(CT, OCL, True)
print(f"\"operation × invariant\" pairs: {len(operations) * count}; by role names: {len(old)}; "
      f"with both association ends: {len(new)}; new obligations: {len(set(new) - set(old))}; "
      f"vanished: {len(set(old) - set(new))}")
for key in sorted(set(new) - set(old)):
    print(f"   {key[0]} × {key[1]}: {'; '.join(new[key])}")
queried, _, _ = matrix(CT, HERE / "delivery_v6_query.ocl", True)
print(f"the same script on the constraints with paid() (exercise 3): {len(queried)} obligations; "
      f"lost compared with the direct notation: {len(set(new) - set(queried))}")
for key in sorted(set(new) - set(queried)):
    print(f"   {key[0]} × {key[1]}")

# ---------------- exercise 5
print("===== Exercise 5")
folder = HERE / "address"
folder.mkdir(exist_ok=True)
CONTRACT = """
operation changeDeliveryAddress(order : Order, address : Address)
  use case: UC14
  actor: Customer
  changes: Delivery.address
  pre R1_beforeHandover: order.status = OrderStatus::created or order.status = OrderStatus::paid or order.status = OrderStatus::preparing or order.status = OrderStatus::ready
  pre R2_addressComplete: address.city.size() > 0 and address.street.size() > 0 and address.building.size() > 0
  effect:
    let d := order.delivery
    set d.address := address
  post Q1_newAddress: order.delivery.address.city = address.city and order.delivery.address.street = address.street and order.delivery.address.building = address.building
end
"""
ct = folder / "contracts_address.ct"
ct.write_text(CT.read_text(encoding="utf-8").rstrip("\n") + "\n" + CONTRACT, encoding="utf-8", newline="\n")
ssd = folder / "ssd_uc14.puml"
ssd.write_text("""@startuml ssd_uc14
' use case: UC14
skinparam monochrome true
hide footbox
actor "Customer" as C
participant ":Delivery platform" as S <<system>>
C -> S : changeDeliveryAddress(order, address)
S --> C : confirmation or rejection
@enduml
""", encoding="utf-8", newline="\n")
(folder / "snapshot_typed.json").write_bytes((P72 / "snapshot_typed.json").read_bytes())

NEW_ADDRESS = {"city": "Kyiv", "street": "Antonovycha", "building": "7"}


def step(address, expect):
    return {"ssd": "ssd_uc14.puml", "steps": [{"op": "changeDeliveryAddress",
            "args": {"order": "@o1", "address": address}, "expected": expect}]}


source = json.loads((P72 / "s1_card.json").read_text(encoding="utf-8"))
segments = source["segments"]
after_accept = next(i for i, s in enumerate(segments) if "acceptOrder" in [k["op"] for k in s["steps"]]) + 1
data = json.loads(json.dumps(source))
data["title"] = "main flow with an address change while preparing; rejection after the handover"
data["segments"] = (segments[:after_accept] + [step(NEW_ADDRESS, "success")] + segments[after_accept:-1]
                    + [step(NEW_ADDRESS, "rejected: R1_beforeHandover")] + segments[-1:])
positive = folder / "s8_address_change.json"
positive.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
data = json.loads(json.dumps(source))
data["title"] = "an empty street — rejection"
data["segments"] = segments[:1] + [step({"city": "Kyiv", "street": "", "building": "7"}, "rejected: R2_addressComplete")]
negative = folder / "s9_incomplete_address.json"
negative.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
scenarios = []
for path in cs.SCEN:
    (folder / path.name).write_bytes(path.read_bytes())
    scenarios.append(folder / path.name)
scenarios += [positive, negative]
ssds = [*cs.SSD, ssd]

lines = ct.read_text(encoding="utf-8").split("\n")
mutants = [m for m in cs.mutants(lines) if m[1] == "changeDeliveryAddress"]
base, rows = analyse(ct, OCL, mutants=mutants, scenarios=scenarios, ssds=ssds)
print(f"findings in the original version: {len(base)}")
for item in sorted(base):
    print("  ", item[0], item[1], item[2], item[3][:200])
print("mutants of the new operation:", summary(rows)[0])
for kind, _, _, text, rules in rows:
    print(f"   {kind} {text[:70]:70} → {', '.join(sorted(rules)) or 'SURVIVED'}")
base, rows = analyse(ct, OCL, scenarios=scenarios, ssds=ssds)
line, alive = summary(rows)
print("all operations:", line)
for kind, op, _, text, _ in alive:
    print(f"   survived: {kind} {op}: {text}")
cells, operations, count = matrix(ct, OCL, True)
mine = sorted(n for o, n in cells if o == "changeDeliveryAddress")
print(f"obligations of the new operation: {len(mine)} {mine}")
domain = parse_domain(cs.MODEL)
roles, _, _ = parse_contracts(ct)
model = Model(domain, roles)
load_ocl(OCL, model)
readers = [n for c, n, ast, _ in model.invs if c not in domain["datatypes"]
           and "Delivery.address" in inv_matrix.reads(model, c, ast)]
print(f"invariants reading Delivery.address: {len(readers)}")

"""Exercise 6.2-3. Operation changePrice, a scenario, and detecting that navigation replaced the price copy.

  python solutions/ch06/6.2/task3.py

Three implementations: (0) correct; (1) a broken effect — a price change rewrites prices in order items;
(2) "navigation instead of copy" — /total is computed from the current product price (p.product.price).
Each is run with the invariant PI and the postcondition Q2, and without them.
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P62 = ROOT / "chapters/ch06/code/p62"
OUT = HERE / "price"
OUT.mkdir(exist_ok=True)
sys.stdout.reconfigure(encoding="utf-8")


def sub(text, old, new, count=1):
    assert text.count(old) == count, old
    return text.replace(old, new)


def write(name, text):
    (OUT / name).write_text(text, encoding="utf-8", newline="\n")
    return OUT / name


INVARIANT = """context Order
inv PI_totalMatchesPaid:
    (self.status <> OrderStatus::cancelled
      and self.payments->select(p | p.kind = PaymentKind::payment)->notEmpty())
      implies self.payments->select(p | p.kind = PaymentKind::payment)->collect(p | p.amount)->sum() = self.total

endpackage"""
Q2 = "  post Q2_historicalPricesUnchanged: product.items->forAll(p | p.price = p.price@pre)\n"


def contract(broken_effect, with_q2):
    effect = "    set product.price := price\n"
    if broken_effect:
        effect += "    for p in product.items:\n      set p.price := price\n"
    return ("\noperation changePrice(product : Product, price : Real)\n  use case: UC10\n  actor: Merchant\n"
            "  pre R1_positive: price > 0\n  effect:\n" + effect + "  post Q1_newPrice: product.price = price\n"
            + (Q2 if with_q2 else "") + "end\n")


base_contracts = (P62 / "contracts_v2.ct").read_text(encoding="utf-8")
base_ocl = (P62 / "delivery_v3.ocl").read_text(encoding="utf-8")
write("ssd_uc10.puml", """@startuml ssd_uc10
' use case: UC10
skinparam monochrome true
hide footbox
actor "Merchant" as M
participant ":Platform deliveries" as S <<system>>
M -> S : changePrice(product, price)
S --> M : price changed
@enduml
""")
full = json.loads((P62 / "s1_card.json").read_text(encoding="utf-8"))
change = {"ssd": "ssd_uc10.puml", "steps": [{"op": "changePrice", "args": {"product": "@prod1", "price": 250},
                                           "expected": "success"}]}
segments = full["segments"]
at = next(i for i, s in enumerate(segments) if s["ssd"] == "ssd_uc7_8.puml")
full["segments"] = segments[:at] + [change] + segments[at:]
full["title"] = "Placing → payment → product price change → delivery"
scenario = write("s9_price_change.json", json.dumps(full, ensure_ascii=False, indent=1) + "\n")
write("snapshot0.json", (P62 / "snapshot0.json").read_text(encoding="utf-8"))
SSD = [P62 / f"ssd_uc{x}.puml" for x in ("1", "2", "4", "5")] + [HERE / "ssd_uc3_6.puml", HERE / "ssd_uc7_8.puml", OUT / "ssd_uc10.puml"]

print(f"{'implementation':<44}{'checks':<16}result")
for label, broken_effect, navigation in (("0. correct", False, False),
                                         ("1. effect rewrites prices in items", True, False),
                                         ("2. /total from the current product price", False, True)):
    for checks, with_checks in (("with PI and Q2", True), ("without PI and Q2", False)):
        ocl = base_ocl
        if navigation:
            ocl = sub(ocl, "derive: self.items->collect(i | i.price * i.qty)->sum()",
                      "derive: self.items->collect(i | i.product.price * i.qty)->sum()")
        if with_checks:
            ocl = sub(ocl, "endpackage", INVARIANT)
        tag = f"{label[0]}_{'with' if with_checks else 'without'}"
        o = write(f"{tag}.ocl", ocl)
        c = write(f"{tag}.ct", base_contracts + contract(broken_effect, with_checks))
        args = [sys.executable, "-I", ROOT / "tools/ssd_check.py", "--model", P62 / "domain_v5.puml", "--sm",
                ROOT / "chapters/ch05/code/p54/order_states_v5.puml", "--ocl", o, "--uc",
                ROOT / "chapters/ch04/code/p43/uc_v3_client.puml", ROOT / "chapters/ch04/code/p43/uc_v3_seller_courier.puml",
                "--specs", HERE / "uc_specs_v4.md", "--contracts", c, "--ssd", *SSD, "--scenario", scenario]
        out = subprocess.run([str(a) for a in args], capture_output=True, encoding="utf-8").stdout
        write(f"{tag}.out.txt", out.replace(str(ROOT), "."))
        found = [x.strip() for x in out.splitlines() if x.strip().startswith("[CO")]
        summary = f"detected, findings {len(found)}" if found else "NOT detected"
        if label.startswith("0"):
            summary = "clean" if not found else f"FALSE ALARM: {len(found)}"
        print(f"{label:<44}{checks:<16}{summary}")
        for x in found[:4]:
            print("      " + x[:170])

"""Exercise 6.2-6. cancelByOperator only in the "Order" context, plus handling the event in "Payments".

  python solutions/ch06/6.2/task6.py

Step A: new contracts with the OLD invariants — shows which invariants are violated between the two operations.
Step B: P2 is weakened ("cancelled without a refund is allowed until the event is processed").
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P62 = ROOT / "chapters/ch06/code/p62"
OUT = HERE / "boundary"
OUT.mkdir(exist_ok=True)
sys.stdout.reconfigure(encoding="utf-8")


def sub(text, old, new, count=1):
    assert text.count(old) == count, (old, text.count(old))
    return text.replace(old, new)


def write(name, text):
    (OUT / name).write_text(text, encoding="utf-8", newline="\n")
    return OUT / name


domain = (P62 / "domain_v5.puml").read_text(encoding="utf-8")
domain = sub(domain, "class Delivery {", "class OrderCancelled {\n  number : String\n  amount : Real\n"
             "  paidOnline : Boolean\n  reason : String\n  time : DateTime\n  processed : Boolean\n}\nclass Delivery {")
domain = sub(domain, "@enduml", 'Order "1" -- "0..1" OrderCancelled : produces >\n@enduml')

contracts = (P62 / "contracts_v2.ct").read_text(encoding="utf-8")
contracts = sub(contracts, "roles:\n", "roles:\n  Order -- OrderCancelled : order / cancellation\n")
start = contracts.index("operation cancelByOperator(")
end = contracts.index("\nend", start) + len("\nend")
NEW = """operation cancelByOperator(order : Order, reason : String)
  use case: UC5, extension 2b (UC12, UC13)
  requirements: SR-07, SR-21
  actor: Support operator
  event: cancel
  pre R1_preparingOrReady: order.status = OrderStatus::preparing or order.status = OrderStatus::ready
  pre R2_reason: reason.size() > 0
  effect:
    create e : OrderCancelled
    set e.number := order.number
    set e.amount := order.total
    set e.paidOnline := order.payments->notEmpty()
    set e.reason := reason
    set e.time := now()
    set e.processed := false
    link order.cancellation := e
    set order.status := OrderStatus::cancelled
  post Q1_cancelled: order.status = OrderStatus::cancelled
  post Q2_eventCreated: order.cancellation.oclIsNew() and not order.cancellation.processed
end

operation handleOrderCancellation(event : OrderCancelled)
  use case: UC13
  requirements: SR-06
  actor: Payment provider
  pre R1_notYetProcessed: not event.processed
  effect:
    if event.paidOnline:
      create p : Payment
      set p.kind := PaymentKind::refund
      set p.amount := event.amount
      set p.time := now()
      let o := event.order
      link o.payments += p
    set event.processed := true
  post Q1_processed: event.processed
  post Q2_refund: event.paidOnline implies event.order.payments->exists(p | p.kind = PaymentKind::refund and p.amount = event.amount)
end"""
contracts = contracts[:start] + NEW + contracts[end:]

ocl = (P62 / "delivery_v3.ocl").read_text(encoding="utf-8")
P2 = "inv P2_cancelledWithoutCharge:\n    self.status = OrderStatus::cancelled\n"
weak = sub(ocl, P2, "inv P2_cancelledWithoutCharge:\n    (self.status = OrderStatus::cancelled\n"
                    "      and (self.cancellation = null or self.cancellation.processed))\n")

sc = json.loads((P62 / "s6_operator.json").read_text(encoding="utf-8"))
sc["segments"].append({"ssd": "ssd_uc13.puml", "steps": [
    {"op": "handleOrderCancellation", "args": {"event": "@ord2"}, "expected": "success"},
    {"op": "handleOrderCancellation", "args": {"event": "@ord2"},
     "expected": "rejected: R1_notYetProcessed"}]})
sc["title"] = "cancellation by the operator and event handling in Payments (with redelivery of the event)"
scenario = write("s11_context_boundary.json", json.dumps(sc, ensure_ascii=False, indent=1) + "\n")
write("snapshot0.json", (P62 / "snapshot0.json").read_text(encoding="utf-8"))
ssd13 = write("ssd_uc13.puml", """@startuml ssd_uc13
' use case: UC13
skinparam monochrome true
hide footbox
actor "Payment provider" as P
participant ":Platform deliveries" as S <<system>>
loop the event is delivered again
  P -> S : handleOrderCancellation(event)
  S --> P : accepted
end
@enduml
""")
d, c = write("domain_boundary.puml", domain), write("contracts_boundary.ct", contracts)


def check(label, ocl_text, tag):
    o = write(f"{tag}.ocl", ocl_text)
    SSD = [P62 / f"ssd_uc{x}.puml" for x in ("1", "2", "4", "5")] + [HERE / "ssd_uc3_6.puml", HERE / "ssd_uc7_8.puml", ssd13]
    args = [sys.executable, "-I", ROOT / "tools/ssd_check.py", "--model", d, "--sm",
            ROOT / "chapters/ch05/code/p54/order_states_v5.puml", "--ocl", o, "--uc",
            ROOT / "chapters/ch04/code/p43/uc_v3_client.puml", ROOT / "chapters/ch04/code/p43/uc_v3_seller_courier.puml",
            "--specs", HERE / "uc_specs_v4.md", "--contracts", c, "--ssd", *SSD, "--scenario", scenario]
    out = subprocess.run([str(x) for x in args], capture_output=True, encoding="utf-8").stdout
    write(f"report_{tag}.out.txt", out.replace(str(ROOT), "."))
    if "Scenario s11" not in out:
        print(out[-1500:])
        return
    table = out[out.index("Scenario s11"):out.index("Findings:")]
    print(f"===== {label}")
    print("\n".join(x for x in table.splitlines() if "cancel" in x.lower() or "handle" in x))
    print(out[out.index("Findings:"):].rstrip())


check("A. old invariants", ocl, "strict")
check("B. P2 weakened between the cancellation and the event handling", weak, "weak")

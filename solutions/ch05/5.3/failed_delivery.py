"""Exercise 5.3-3. Two rules for a failed delivery: changes of the "Delivery" and "Payments" models and of the context map.

  python solutions/ch05/5.3/failed_delivery.py

Rule A "repeated attempt": one repeated attempt; after the second failure the parcel is returned to the merchant
and the customer gets back the amount without the delivery fee.
Rule B "immediate return": after the first failure the order is closed, the customer gets back the whole amount
and the platform pays for the delivery.
The script builds both variants from a common base, counts the changed lines and runs scenarios on the machines.
"""
import difflib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")
import sm_exec  # noqa: E402
from context_cycles import analyse  # noqa: E402

BASE = {
    "delivery_states.puml": """@startuml delivery
[*] --> awaitingCourier : shipmentCreated
awaitingCourier --> assigned : courierAssigned
assigned --> enRoute : pickedUpFromMerchant
enRoute --> delivered : handoverConfirmed / publish DeliveryCompleted
enRoute --> failedAttempt : attemptFailed
delivered --> [*]
@enduml
""",
    "payment_states.puml": """@startuml payment
[*] --> initiated : create
initiated --> confirmed : paymentConfirmed
initiated --> declined : paymentDeclined
confirmed --> refunding : orderCancelled / initiateRefund
refunding --> refunded : moneyReturned
@enduml
""",
    "context_map.puml": (ROOT / "chapters/ch05/figures/fig5_8_context_map.puml").read_text(encoding="utf-8"),
    "events.md": """| Event | Publisher | Consumers | Data |
| --- | --- | --- | --- |
| OrderPaid | Orders | Delivery | number, address, window |
| DeliveryCompleted | Delivery | Orders | number, time |
""",
}


def sub(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


A = dict(BASE)
A["delivery_states.puml"] = sub(BASE["delivery_states.puml"], "delivered --> [*]\n",
    "failedAttempt --> enRoute : retryAttempt\n"
    "failedAttempt --> returningToMerchant : secondAttemptFailed\n"
    "returningToMerchant --> returnedToMerchant : merchantAcceptedReturn / publish DeliveryNotCompleted\n"
    "returnedToMerchant --> [*]\ndelivered --> [*]\n")
A["payment_states.puml"] = sub(BASE["payment_states.puml"], "refunding --> refunded",
    "confirmed --> partialRefund : deliveryNotCompleted / refundWithoutDeliveryFee\n"
    "partialRefund --> refunded : moneyReturned\nrefunding --> refunded")
A["context_map.puml"] = sub(BASE["context_map.puml"], "@enduml",
    'ORD ..> DEL : "D ← U [PL]: event DeliveryNotCompleted"\nPAY ..> DEL : "D [ACL] ← U [PL]: event DeliveryNotCompleted"\n@enduml')
A["events.md"] = BASE["events.md"] + ("| DeliveryAttemptFailed | Delivery | Customers (notification) | number, reason, attempt No. |\n"
    "| DeliveryNotCompleted | Delivery | Orders, Payments | number, reason, delivery fee |\n")

B = dict(BASE)
B["delivery_states.puml"] = sub(BASE["delivery_states.puml"], "enRoute --> failedAttempt : attemptFailed\n",
    "enRoute --> failedAttempt : attemptFailed / publish DeliveryNotCompleted\nfailedAttempt --> [*]\n")
B["payment_states.puml"] = sub(BASE["payment_states.puml"], "refunding --> refunded",
    "confirmed --> refunding : deliveryNotCompleted / initiateRefund\nrefunding --> refunded")
B["context_map.puml"] = A["context_map.puml"]
B["events.md"] = BASE["events.md"] + "| DeliveryNotCompleted | Delivery | Orders, Payments | number, reason |\n"

SCENARIOS = {
    "A": [("delivery_states.puml", "second attempt succeeds",
           ["courierAssigned", "pickedUpFromMerchant", "attemptFailed", "retryAttempt", "handoverConfirmed"]),
          ("delivery_states.puml", "two failures",
           ["courierAssigned", "pickedUpFromMerchant", "attemptFailed", "secondAttemptFailed", "merchantAcceptedReturn"]),
          ("payment_states.puml", "partial refund", ["paymentConfirmed", "deliveryNotCompleted", "moneyReturned"])],
    "B": [("delivery_states.puml", "one failure", ["courierAssigned", "pickedUpFromMerchant", "attemptFailed"]),
          ("payment_states.puml", "full refund", ["paymentConfirmed", "deliveryNotCompleted", "moneyReturned"])],
}

for key, files in (("A", A), ("B", B)):
    d = HERE / ("rule_a" if key == "A" else "rule_b")
    d.mkdir(exist_ok=True)
    print(f"===== Rule {key}")
    total = {}
    for name, text in files.items():
        (d / name).write_text(text, encoding="utf-8", newline="\n")
        lines = [l for l in difflib.unified_diff(BASE[name].splitlines(), text.splitlines(), lineterm="", n=0)
                 if l[:1] in "+-" and not l.startswith(("+++", "---"))]
        total[name] = len(lines)
    print("   changed lines: " + ", ".join(f"{k} {v}" for k, v in total.items()) + f"; total {sum(total.values())}")
    for model, title, events in SCENARIOS[key]:
        trans, behav = sm_exec.load(d / model)
        log = []
        m = sm_exec.Machine(trans, behav, lambda _t, s: log.append(s))
        m.run([(i, e) for i, e in enumerate(events, 1)])
        final = (m.timeline[-2][1] + " → end") if m.done else m.state
        dropped = sum("DISCARDED" in x for x in log)
        print(f"   {title:<22} → {final}; discarded events {dropped}")
    analyse(d / "context_map.puml")

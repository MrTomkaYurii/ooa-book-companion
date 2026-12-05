"""Exercise 6.2-1. Specifications of UC6 and UC8 and extensions in the SSDs; checked by ssd_check.py.

  python solutions/ch06/6.2/task1.py
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P62 = ROOT / "chapters/ch06/code/p62"
sys.stdout.reconfigure(encoding="utf-8")


def sub(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


UC8 = """
# UC8 Pick up order
Level: user goal
Primary actor: Courier
Stakeholders and interests: Courier — not wait for an order that is not ready and pick up their own one; Merchant — hand the order only to the assigned courier; Customer — get the food hot.
Preconditions: The order is in the "ready" state; a courier is assigned.
Minimal guarantees: The order is not handed over without checking the code [SR-25].
Success guarantees: The order is in the "handedToCourier" state; the customer is notified.
Trigger: The assigned courier arrives at the venue.
Main scenario:
1. The courier receives from the merchant the packed order with the code.
2. The courier passes the order code to the system (UC11).
3. The system checks the code against the order code. [SR-25]
4. The system moves the order to the "handedToCourier" state {courierPickedUp}
5. The system informs the customer that the order is handed to the courier. [SR-22]
Extensions:
1a. The courier arrived before the order was ready:
  1. The system defers the courier's confirmation until the transition to the "ready" state. [SR-09]
  2. The scenario returns to step 2.
3a. The code does not match:
  1. The system informs the courier that the code does not match.
  2. The scenario returns to step 2.
*a. The order is cancelled by the operator before the courier picked it up:
  1. The system informs the courier that the order is cancelled.
  2. The scenario ends in failure.
Requirements: SR-25, SR-22, SR-09
"""
uc6 = (ROOT / "solutions/ch04/4.3/uc6.md").read_text(encoding="utf-8")
specs = (ROOT / "chapters/ch05/code/p54/uc_specs_v3.md").read_text(encoding="utf-8").rstrip() + "\n\n" + uc6 + UC8
(HERE / "uc_specs_v4.md").write_text(specs, encoding="utf-8", newline="\n")

s36 = (P62 / "ssd_uc3_6.puml").read_text(encoding="utf-8")
s36 = sub(s36, "M -> S : acceptOrder(order)\nactivate S\n",
          "break UC6.2a: the customer has already cancelled the order\n  M -> S : acceptOrder(order)\n"
          "  S --> M : rejection(orderCancelled)\nend\n"
          "M -> S : acceptOrder(order)\nactivate S\n")
s36 = sub(s36, "S -> Map : distancesToFreeCouriers(merchantAddress)\n",
          "opt UC6.4a: there are no free couriers\n  S ->> M : courierSearchContinues(number)\nend\n"
          "S -> Map : distancesToFreeCouriers(merchantAddress)\n")
s78 = (P62 / "ssd_uc7_8.puml").read_text(encoding="utf-8")
s78 = sub(s78, "Cr -> S : pickUpOrder(order, courier, code)\nalt the code does not match\n",
          "break UC8.*a: order cancelled by the operator before handover\n  S ->> Cr : orderCancelled(number)\nend\n"
          "opt UC8.1a: the courier arrived before readiness — confirmation deferred\n"
          "  S ->> Cr : waitUntilReady(number)\nend\n"
          "Cr -> S : pickUpOrder(order, courier, code)\nalt UC8.3a: the code does not match\n")
(HERE / "ssd_uc3_6.puml").write_text(s36, encoding="utf-8", newline="\n")
(HERE / "ssd_uc7_8.puml").write_text(s78, encoding="utf-8", newline="\n")

OTHER = [P62 / f"ssd_uc{x}.puml" for x in ("1", "2", "4", "5")]
SCEN = [P62 / f"s{x}.json" for x in ("1_card", "2_cash", "3_minorder", "4_timeout", "5_cancel", "6_operator")]
SCEN += [HERE / "s7_cancel_unpaid.json", HERE / "s8_operator_ready_cash.json"]


def run(label, spec_file, changed):
    args = [sys.executable, "-I", ROOT / "tools/ssd_check.py", "--model", P62 / "domain_v5.puml", "--sm",
            ROOT / "chapters/ch05/code/p54/order_states_v5.puml", "--ocl", P62 / "delivery_v3.ocl", "--uc",
            ROOT / "chapters/ch04/code/p43/uc_v3_client.puml", ROOT / "chapters/ch04/code/p43/uc_v3_seller_courier.puml",
            "--specs", spec_file, "--contracts", P62 / "contracts_v2.ct", "--ssd", *OTHER, *changed, "--scenario", *SCEN]
    out = subprocess.run([str(a) for a in args], capture_output=True, encoding="utf-8").stdout
    tail = out[out.rindex("Findings:"):] if "Findings:" in out else "\n".join(out.splitlines()[-3:])
    print(f"== {label}\n{tail.rstrip()}")


run("new specifications only, SSDs unchanged", HERE / "uc_specs_v4.md", [P62 / "ssd_uc3_6.puml", P62 / "ssd_uc7_8.puml"])
run("new specifications and extended SSDs", HERE / "uc_specs_v4.md", [HERE / "ssd_uc3_6.puml", HERE / "ssd_uc7_8.puml"])

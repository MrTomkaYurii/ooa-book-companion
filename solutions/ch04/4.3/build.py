"""Exercises 4.3-2 and 4.3-3. Builds derived models from the book's artefacts and runs all the checks of the section.

  python solutions/ch04/4.3/build.py
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P43 = ROOT / "chapters/ch04/code/p43"
B = HERE / "v4b"
B.mkdir(exist_ok=True)
sys.stdout.reconfigure(encoding="utf-8")


def replace(text, old, new, count=1):
    assert text.count(old) == count, (old, text.count(old))
    return text.replace(old, new)


def write(path, text):
    path.write_text(text, encoding="utf-8", newline="\n")


sm = (P43 / "order_states_v4.puml").read_text(encoding="utf-8")
write(HERE / "order_states_uc4.puml", replace(sm, "delivered --> [*]",
      "handedToCourier --> notDelivered : customerRefused\nnotDelivered --> [*]\ndelivered --> [*]"))
b = sm.replace("order_states_v4", "order_states_v4b")
write(B / "order_states_v4b.puml", replace(b, "cancel / compensateMerchant\n",
                                           "cancel / compensateMerchant; releaseCourier\n", 2))
req = json.loads((P43 / "requirements_v4.json").read_text(encoding="utf-8"))
req["version"] += " + SR-28 (exercise 4.3-3)"
req["models"]["state_machine"] = "order_states_v4b.puml"
rel = "../../../../chapters/ch04/code/p43/"
for key in ("domain", "ocl", "adr"):
    req["models"][key] = rel + req["models"][key]
req["models"]["c4"] = [rel + x for x in req["models"]["c4"]]
req["system_requirements"].append({
    "id": "SR-28",
    "text": "When an order with an assigned courier is cancelled in the \"preparing\" or \"ready\" state, the system "
             "shall release the assigned courier.",
    "type": "functional", "parent": "StR-06", "priority": "must",
    "rationale": "ADR-0007: otherwise the assigned courier waits for a cancelled order", "verification": "test",
    "trace": ["uc:UC5", "transition:preparing->cancelled", "transition:ready->cancelled", "class:Courier"]})
write(B / "requirements_v4b.json", json.dumps(req, ensure_ascii=False, indent=1) + "\n")
specs = (P43 / "uc_specs_v2.md").read_text(encoding="utf-8")
write(B / "uc_specs_v3.md", replace(specs, "Requirements: SR-05, SR-06, SR-21", "Requirements: SR-05, SR-06, SR-21, SR-28"))
st = (P43 / "stories_v2.feature").read_text(encoding="utf-8")
st = replace(st, "Use case: UC5, UC12; requirements: SR-21, SR-07\n", "Use case: UC5, UC12; requirements: SR-21, SR-07, SR-28\n")
st = replace(st, "    And the action \"compensateMerchant\" has been performed\n", """    And the action "compensateMerchant" has been performed
    And the action "releaseCourier" has been performed

  Scenario: the courier is also released when a ready order is cancelled
    Given an order in the "ready" state
    When the event "cancel" occurs
    Then the order is in the "cancelled" state
    And the action "releaseCourier" has been performed
""")
write(B / "stories_v3.feature", st)

UC = [P43 / "uc_v3_client.puml", P43 / "uc_v3_seller_courier.puml"]
REQ4 = P43 / "requirements_v4.json"


def tool(name, *args):
    r = subprocess.run([sys.executable, str(ROOT / "tools" / name), *map(str, args)], capture_output=True,
                       encoding="utf-8")
    return r.stdout.rstrip() if r.stdout else r.stderr


def save(path, parts):
    text = "\n".join(parts) + "\n"
    write(path, text)
    keep = [x for x in text.splitlines() if x.startswith(("==", "[no", "      ", "Summary", "Execution"))]
    print(f"--- {path.name}")
    print("\n".join(keep))


save(HERE / "uc6.out.txt", [tool("spec_check.py", "uc", HERE / "uc6.md", REQ4, P43 / "order_states_v4.puml", *UC)])
save(HERE / "uc4.out.txt", [
    "== UC4 with extensions on the version 4 machine",
    tool("spec_check.py", "uc", HERE / "uc4_ext.md", REQ4, P43 / "order_states_v4.puml", *UC),
    "== the same with the transition handedToCourier → notDelivered",
    tool("spec_check.py", "uc", HERE / "uc4_ext.md", REQ4, HERE / "order_states_uc4.puml", *UC)])
v4b = [B / "requirements_v4b.json", B / "order_states_v4b.puml"]
save(B / "all.out.txt", [
    "== req_check", tool("req_check.py", v4b[0]),
    "== uc_check", tool("uc_check.py", v4b[0], *UC),
    "== spec_check uc", tool("spec_check.py", "uc", B / "uc_specs_v3.md", *v4b, *UC),
    "== spec_check stories", tool("spec_check.py", "stories", B / "stories_v3.feature", *v4b, *UC),
    "== negative check: the new stories on the old version 4 machine",
    tool("spec_check.py", "stories", B / "stories_v3.feature", v4b[0], P43 / "order_states_v4.puml", *UC)])

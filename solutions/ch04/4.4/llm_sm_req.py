"""Exercise 4.4-4. A state machine from an LLM from the requirements of version 4; the specifications and stories of 4.3 are executed.

  python solutions/ch04/4.4/llm_sm_req.py     - 3 runs (cache in runs/)

The request holds the texts of the system requirements and the names of states, events and actions (otherwise the
scenarios are not comparable). State aliases are expanded by the same function as in exercise 3.3-5.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.path.insert(0, str(HERE.parents[1] / "ch03/3.3"))
sys.stdout.reconfigure(encoding="utf-8")
from llm import ask, code_block  # noqa: E402

P43 = ROOT / "chapters/ch04/code/p43"
REQ = P43 / "requirements_v4.json"
req = json.loads(REQ.read_text(encoding="utf-8"))
source = (HERE.parents[1] / "ch03/3.3/llm_sm.py").read_text(encoding="utf-8")
namespace = {"re": re}
exec(source[source.index("def normalize("):source.index("def actions(")], namespace)
normalize = namespace["normalize"]

PROMPT = """Build a UML state machine of an order of a food delivery platform in PlantUML from the system requirements.
States (exactly these names): created, paid, preparing, ready, handedToCourier, delivered, cancelled.
Events (exactly these names): paymentConfirmed, merchantAccepted, merchantMarkedReady, courierPickedUp,
confirmDelivery, cancel, after(15 min).
Actions (exactly these names): reserveProducts, releaseReservation, notifyMerchant, notifyCustomer, refundMoney,
compensateMerchant, assignCourier, releaseKitchen.
Syntax: "A --> B : event [guard] / action"; state actions "state A : entry / action" (also exit);
a deferred event "state A : defer / event". Answer with PlantUML only in a single ``` block.

Requirements:
""" + "\n".join(f"{r['id']}: {r['text']}" for r in req["system_requirements"])


def spec_check(kind, text_file, sm):
    out = subprocess.run([sys.executable, str(ROOT / "tools/spec_check.py"), kind, str(text_file), str(REQ), str(sm),
                          str(P43 / "uc_v3_client.puml"), str(P43 / "uc_v3_seller_courier.puml")],
                         capture_output=True, encoding="utf-8")
    if out.returncode and not out.stdout:
        return "tool error: " + out.stderr.strip().splitlines()[-1], []
    lines = out.stdout.splitlines()
    summary = next(x for x in lines if x.startswith("Execution"))
    failed = [x.strip() for x in lines if x.strip().startswith("[NO ]") and not re.match(r"\[NO \] (SpR|StoryR)\d", x.strip())]
    return summary.split(": ", 1)[1], failed


for seed in (1, 2, 3):
    rec = ask(HERE, f"smreq_s{seed}", PROMPT, seed=seed)
    text, aliases = normalize(code_block(rec["content"]))
    # without an initial transition the state machine cannot be executed: it is added and reported
    missing = "[*]" + " -->" not in text
    if missing:
        text = text.replace("@startuml", "@startuml\n[*] --> created : place", 1)
    sm = HERE / "runs" / f"smreq_s{seed}.puml"
    sm.write_text(text, encoding="utf-8", newline="\n")
    print(f"== run {seed} (aliases expanded {aliases})")
    if missing:
        print("   no initial transition in the answer: [*] --> created added for execution")
    for label, kind, f in (("specifications", "uc", P43 / "uc_specs_v2.md"),
                           ("stories", "stories", P43 / "stories_v2.feature")):
        summary, failed = spec_check(kind, f, sm)
        print(f"   {label}: {summary}")
        for x in failed:
            print("      " + x[:230])
print("== Reference order_states_v4.puml")
for label, kind, f in (("specifications", "uc", P43 / "uc_specs_v2.md"), ("stories", "stories", P43 / "stories_v2.feature")):
    print(f"   {label}: {spec_check(kind, f, P43 / 'order_states_v4.puml')[0]}")

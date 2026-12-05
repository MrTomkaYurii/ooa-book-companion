"""Exercise 6.1-6. An LLM builds an activity diagram of the process from the specifications v3; checked by activity_check.py.

  python solutions/ch06/6.1/llm_activity.py     - 3 runs (cache in runs/)

So as not to translate by hand, the request defines the textual .act format with a description of the constructs and a
short example from another domain.
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from llm import ask, code_block  # noqa: E402

P54 = ROOT / "chapters/ch05/code/p54"
FORMAT = """Format .act (one declaration per line):
activity <Name>; context Order
node <id> <kind> "<label>"     kind: initial | final | flowFinal | action | object | decision |
                               merge | fork | join | timeEvent | signalEvent
lane <Name>: <id>, <id>
flow <id> -> <id> [guard]      guard: attribute = value | attribute <> value | else
region <R>: <id>, <id>; interrupted by <event id> -> <target id>
The label of an object node: "Order [state]".
Example (another domain):
activity BookLoan; context Order
node s initial
node a1 action "Choose a book"
node d1 decision
node a2 action "Give out the book"
node a3 action "Refuse"
node m1 merge
node f final
lane Reader: s, a1
lane Librarian: d1, a2, a3, m1, f
flow s -> a1
flow a1 -> d1
flow d1 -> a2 [debt = none]
flow d1 -> a3 [else]
flow a2 -> m1
flow a3 -> m1
flow m1 -> f"""
spec = (P54 / "uc_specs_v3.md").read_text(encoding="utf-8")
PROMPT = f"""Build a UML 2.5.1 activity diagram of the order fulfilment process (from placing to handing over, with
cancellations and the payment time-out) from the use case specifications. The order attribute paymentMethod has the
values card, cash, wallet. Order states: created, paid, preparing, ready, handedToCourier, delivered, cancelled.
{FORMAT}
Answer with the model in the .act format only, in a single ``` block.

{spec}"""

for seed in (1, 2, 3):
    rec = ask(HERE, f"act_s{seed}", PROMPT, seed=seed, num_predict=4000)
    f = HERE / "runs" / f"act_s{seed}.act"
    f.write_text(code_block(rec["content"]), encoding="utf-8", newline="\n")
    r = subprocess.run([sys.executable, str(ROOT / "tools/activity_check.py"), str(f), "--domain",
                        str(P54 / "domain_v4.puml"), "--sm", str(P54 / "order_states_v5.puml")],
                       capture_output=True, encoding="utf-8")
    print(f"== run {seed} ({rec['eval_count']} tokens, {rec['done_reason']})")
    if r.returncode or "Summary" not in r.stdout:
        print("   the tool could not read the model: " + r.stderr.strip().splitlines()[-1][:200])
        continue
    for line in r.stdout.splitlines():
        if line.startswith(("Activity", "Token game", "[NO ", "[info] state machine transitions", "Summary")):
            print("   " + line[:230])
        elif line.startswith("      ") and "never fires" not in line:
            print("   " + line[:200])
    text = f.read_text(encoding="utf-8")
    declared = set(re.findall(r"^node\s+(\S+)", text, re.M))
    used = {x for pair in re.findall(r"^flow\s+(\S+)\s*->\s*(\S+)", text, re.M) for x in pair}
    lanes = re.findall(r"^lane\s+([^:]+):", text, re.M)
    print(f"   nodes without any flow: {len(declared - used)}; lanes: {', '.join(lanes) or 'none'}")

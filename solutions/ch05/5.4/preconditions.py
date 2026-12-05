"""Exercise 5.4-3. The preconditions of UC2 *a and US-04 concern online payment only; regression for both values.

  python solutions/ch05/5.4/preconditions.py

spec_check.py has no preconditions on attribute values, so the precondition is written in the text itself
("online payment"), and before running the tool this script REMOVES the scenarios whose precondition does not hold
for the given paymentMethod value, and reports how many were removed. This is a wrapper, not a feature of the tool.
A criterion of its own is added for cash: the payment timeout does not cancel the order.
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P43, P54 = ROOT / "chapters/ch04/code/p43", ROOT / "chapters/ch05/code/p54"
sys.stdout.reconfigure(encoding="utf-8")
UC = [P43 / "uc_v3_client.puml", P43 / "uc_v3_seller_courier.puml"]


def sub(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


specs = (P54 / "uc_specs_v3.md").read_text(encoding="utf-8")
specs = sub(specs, "*a. The payment is not confirmed within 15 min after placing: {after(15 min)}",
            "*a. Online payment: the payment is not confirmed within 15 min after placing: {after(15 min)}")
stories = (P43 / "stories_v2.feature").read_text(encoding="utf-8")
stories = sub(stories, "  Scenario: the order is not paid in time\n    Given an order in the \"created\" state\n",
              "  Scenario: the order is not paid in time\n    Given an order in the \"created\" state with online payment\n")
stories = sub(stories, "    And the action \"releaseReservation\" has been performed\n",
              "    And the action \"releaseReservation\" has been performed\n\n  Scenario: a cash order is not cancelled by the payment timeout\n"
              "    Given an order in the \"created\" state with cash payment\n    When the event \"after(15 min)\" occurs\n"
              "    Then the order is in the \"created\" state\n")
(HERE / "uc_specs_v4.md").write_text(specs, encoding="utf-8", newline="\n")
(HERE / "stories_v3.feature").write_text(stories, encoding="utf-8", newline="\n")


def applicable(text, value):
    dropped = 0
    online, cash = value != "cash", value == "cash"
    if not online:
        text, n = re.subn(r"^\*a\. Online payment:.*\n(?:^  .*\n)+", "", text, flags=re.M)
        dropped += n
        text, n = re.subn(r"\n  Scenario:[^\n]*\n    Given[^\n]*with online payment\n(?:    [^\n]*\n)+", "\n", text)
        dropped += n
    if not cash:
        text, n = re.subn(r"\n  Scenario:[^\n]*\n    Given[^\n]*with cash payment\n(?:    [^\n]*\n)+", "\n", text)
        dropped += n
    return text, dropped


for value in ("card", "cash"):
    for kind, name, text in (("uc", "specs.md", specs), ("stories", "stories.feature", stories)):
        filtered, dropped = applicable(text, value)
        f = Path(tempfile.mkdtemp()) / name
        f.write_text(filtered, encoding="utf-8")
        r = subprocess.run([sys.executable, str(ROOT / "tools/spec_check.py"), kind, str(f),
                            str(P54 / "requirements_v5.json"), str(P54 / "order_states_v5.puml"), *map(str, UC),
                            "--var", f"paymentMethod={value}"], capture_output=True, encoding="utf-8")
        lines = [x for x in r.stdout.splitlines() if x.startswith(("Execution", "Summary", "[no"))]
        print(f"paymentMethod={value:<6} {kind:<8} inapplicable scenarios removed: {dropped}; " + "; ".join(lines))
        if "Summary: findings 0" not in r.stdout:
            print(r.stdout)

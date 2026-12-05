"""Exercise 4.1-4. Extending the vague-term dictionary of req_check.py and checking for false positives.

  python solutions/ch04/4.1/vague_ext.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from req_check import VAGUE  # noqa: E402

NEW = {  # stem: (regular expression, example of a defective requirement)
    "reliabl": (r"reliabl\w*", "The system shall reliably store orders."),
    "robust": (r"robust\w*", "The system shall provide robust product search."),
    "easy": (r"easy|easily", "The system shall allow the merchant to easily change the menu."),
    "understandabl": (r"understandabl\w*", "The system shall show understandable error messages."),
    "acceptabl": (r"acceptabl\w*", "The system shall respond within an acceptable time."),
}
REJECTED = {"minim": r"minim\w*", "availab": r"availab\w*"}
SUITES = ["chapters/ch04/code/p41/requirements_v2.json", "chapters/ch04/code/p42/requirements_v3.json",
          "chapters/ch04/code/p43/requirements_v4.json", "solutions/ch04/4.1/library/requirements_v2.json"]


def hits(rx, suite):
    data = json.loads((ROOT / suite).read_text(encoding="utf-8"))
    return [(r["id"], m) for r in data["system_requirements"]
            for m in re.findall(r"(?<![\w])(?:" + rx + r")", r["text"].lower())]


old = "|".join(VAGUE.values())
print("1. New stems: does the book's dictionary see them and does the extended one")
for stem, (rx, sample) in NEW.items():
    low = sample.lower()
    print(f"   {stem:<14} book: {'yes' if re.search(old, low) else 'no ':<4} extended: "
          f"{'yes' if re.search(rx, low) else 'no'}   «{sample}»")
print("2. False positives of the new stems on clean sets")
for suite in SUITES:
    found = [h for rx, _ in NEW.values() for h in hits(rx, suite)]
    print(f"   {suite}: {len(found)} {found or ''}")
print("3. Rejected candidates (they fire on correct requirements)")
for stem, rx in REJECTED.items():
    found = hits(rx, SUITES[0])
    print(f"   {stem:<10} hits on requirements_v2: {len(found)}: "
          + "; ".join(f"{i} «{w}»" for i, w in found[:5]))

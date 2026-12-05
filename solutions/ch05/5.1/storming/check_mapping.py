"""Exercise 5.1-2. Whether the case models contain the elements to which the storming sticky notes are mapped."""
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from spec_check import Automaton  # noqa: E402

sm = Automaton(ROOT / "solutions/ch04/4.3/v4b/order_states_v4b.puml")
reqs = {r["id"] for r in json.loads((ROOT / "solutions/ch04/4.3/v4b/requirements_v4b.json").read_text(
    encoding="utf-8"))["system_requirements"]}
for row in csv.DictReader((HERE / "mapping.csv").open(encoding="utf-8"), delimiter=";"):
    if not row["transition"]:
        print(f"{row['code']}: NO counterpart in the models — {row['UML element (table 5.7)']}")
        continue
    src, dst = row["transition"].split("->")
    found = [t for t in sm.trans if t["src"] == src and t["dst"] == dst]
    if not found:
        print(f"{row['code']}: there is no transition {row['transition']}")
        continue
    end, actions, _log, rejected = sm.run(src, [found[0]["trigger"]])
    problems = []
    if row["action"] and row["action"] not in actions:
        problems.append(f"the action \"{row['action']}\" is not performed on the transition (there are: {', '.join(actions) or 'none'})")
    if row["requirement"] not in reqs:
        problems.append(f"there is no requirement {row['requirement']}")
    print(f"{row['code']}: {row['transition']} [{found[0]['trigger']}] — " + ("; ".join(problems) or "present in the model"))

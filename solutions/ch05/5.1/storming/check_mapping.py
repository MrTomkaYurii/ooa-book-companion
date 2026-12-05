"""Завдання 5.1-2. Чи є в моделях кейсу елементи, на які відображено стікери штурму."""
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from spec_check_uk import Automaton  # noqa: E402

sm = Automaton(ROOT / "solutions/ch04/4.3/v4b/order_states_v4b.puml")
reqs = {r["id"] for r in json.loads((ROOT / "solutions/ch04/4.3/v4b/requirements_v4b.json").read_text(
    encoding="utf-8"))["системні_вимоги"]}
for row in csv.DictReader((HERE / "mapping.csv").open(encoding="utf-8"), delimiter=";"):
    if not row["перехід"]:
        print(f"{row['код']}: у моделях відповідника НЕМАЄ — {row['елемент UML (табл. 5.7)']}")
        continue
    src, dst = row["перехід"].split("->")
    found = [t for t in sm.trans if t["src"] == src and t["dst"] == dst]
    if not found:
        print(f"{row['код']}: переходу {row['перехід']} немає")
        continue
    end, actions, _log, rejected = sm.run(src, [found[0]["trigger"]])
    problems = []
    if row["дія"] and row["дія"] not in actions:
        problems.append(f"дії «{row['дія']}» під час переходу немає (є: {', '.join(actions) or 'жодних'})")
    if row["вимога"] not in reqs:
        problems.append(f"вимоги {row['вимога']} немає")
    print(f"{row['код']}: {row['перехід']} [{found[0]['trigger']}] — " + ("; ".join(problems) or "є в моделі"))

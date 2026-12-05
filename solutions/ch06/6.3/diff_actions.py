"""Exercise 6.3-2. Comparing the transition actions of v5 and v6, and cancellation during Execution.

  python solutions/ch06/6.3/diff_actions.py

A step is compared by the set of action names (ignoring entry/exit/transition, since the hierarchy legitimately changes it).
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from hsm import Machine, run_scenario  # noqa: E402
from model_evolution import parse_domain  # noqa: E402

P63 = ROOT / "chapters/ch06/code/p63"
V5 = ROOT / "chapters/ch05/code/p54/order_states_v5.puml"
V6 = P63 / "order_states_v6.puml"
DOMAIN = ROOT / "chapters/ch06/code/p62/domain_v5.puml"
STATUSES = set(parse_domain(DOMAIN)["enums"]["OrderStatus"])


def effects(entry):
    return sorted(a.split("/", 1)[1] for a in entry["actions"] if "/" in a and not a.startswith("aborted"))


def steps(path, sc):
    run = run_scenario(Machine(path), sc, STATUSES)
    return [e for e in run.events_log if e["source"] == "pool"]


def compare(a_path, b_path, files):
    total = 0
    for f in files:
        sc = json.loads(f.read_text(encoding="utf-8"))
        for x, y in zip(steps(a_path, sc), steps(b_path, sc)):
            ex, ey = effects(x), effects(y)
            if ex != ey:
                total += 1
                print(f"      {f.stem}: {x['event']}: only A {sorted(set(ex) - set(ey)) or '—'}; "
                      f"only B {sorted(set(ey) - set(ex)) or '—'}")
    return total


def scenario(name, title, payment, events):
    f = HERE / f"{name}.json"
    body = {"title": title, "context": {"paymentMethod": payment}, "events": events}
    f.write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return f


files = sorted(P63.glob("w*.json"))
cash = scenario("s_cash_cancel", "a cash order is cancelled during execution", "cash",
                [[0, "place"], [3, "merchantAccepted"], [5, "acceptAssignment"], [8, "cancel"]])
late = scenario("s_late_accept", "the courier accepts the assignment 1 min after cancellation", "card",
                [[0, "place"], [2, "paymentConfirmed"], [5, "merchantAccepted"], [8, "cancel"],
                 [9, "acceptAssignment"]])
print(f"== 1. v5 (A) and v6 (B) on {len(files)} scenarios of the book")
n = compare(V5, V6, files)
print(f"   steps with different actions: {n}")
print("== 2. Cash + cancellation during execution")
n = compare(V5, V6, [cash])
print(f"   steps with different actions: {n}")
last = steps(V6, json.loads(late.read_text(encoding="utf-8")))[-1]
print(f"== 3. v6: acceptAssignment after cancellation → {last['result']}; status \"{last['after']}\"; "
      f"actions {len(last['actions'])}")

text = V6.read_text(encoding="utf-8")
old = "Execution --> cancelled : cancel / compensateMerchant; releaseCourier; refundMoney\n"
assert text.count(old) == 1
new = ("Execution --> cancelled : cancel [paymentMethod <> cash] / compensateMerchant; releaseCourier; refundMoney\n"
       "Execution --> cancelled : cancel [paymentMethod = cash] / compensateMerchant; releaseCourier\n")
fixed = HERE / "order_states_v6_fix.puml"
fixed.write_text(text.replace(old, new), encoding="utf-8", newline="\n")
print("== 4. Fix: two transitions guarded by the payment method")
n = compare(V5, fixed, files + [cash, late])
print(f"   v5 ↔ v6fix on {len(files) + 2} scenarios: steps with different actions {n}")
for command in (["check", fixed], ["diff", V6, fixed, *files]):
    r = subprocess.run([sys.executable, str(ROOT / "tools/hsm.py"), *map(str, command), "--model", str(DOMAIN)],
                       capture_output=True, encoding="utf-8")
    print(f"   hsm {command[0]}: " + r.stdout.strip().splitlines()[-1])

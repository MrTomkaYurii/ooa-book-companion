"""Exercise 8.3-5. The 101 checks and the mutation score of the implementation with states; comparison with 8.2.

  python solutions/ch08/8.3/make_state.py && python solutions/ch08/8.3/state_eval.py
"""
import ast
import collections
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P82 = ROOT / "chapters/ch08/code/p82"
for p in (P82, HERE, ROOT / "tools"):
    sys.path.insert(0, str(p))
import checks  # noqa: E402
import delivery_state  # noqa: E402
import extra_tests  # noqa: E402
import run_cases  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
checks.POST = checks.INV = True
failed = run_cases.run_all(delivery_state, checks)
extra = extra_tests.run_extra(delivery_state, checks)
total = len(run_cases.CASES) + len(extra_tests.TESTS)
print(f"101 checks: run {total}, failed {len(failed) + len(extra)} {extra or ''}")
assert total == 101 and not failed and not extra

results = {}
for label, source in (("v2 (8.2)", P82 / "delivery.py"), ("with states", HERE / "delivery_state.py")):
    out = HERE / "mutants.tmp.json"
    run = subprocess.run([sys.executable, "-I", str(P82 / "mutate.py"), "--src", str(source), "--json", str(out)],
                         capture_output=True, encoding="utf-8", timeout=900)
    assert out.exists(), run.stderr[-800:]
    results[label] = json.loads(out.read_text(encoding="utf-8"))
    out.unlink()
    if label == "with states":
        (HERE / "mutate_state.out.txt").write_text(run.stdout, encoding="utf-8", newline="\n")


def line(rows):
    n = len(rows)
    return f"{n:5} " + " ".join(f"{sum(r[o] for r in rows):4} ({100 * sum(r[o] for r in rows) / n:5.1f} %)"
                                for o in "ABCD") if n else "    0"


print(f"\n{'':44}{'mut.':>5} {'A':>13} {'B':>13} {'C':>13} {'D':>13}")
for label, rows in results.items():
    print(f"{label + ': all':44}{line(rows)}")
old = [r for r in results["v2 (8.2)"] if r["class"] == "Order"]
new_order = [r for r in results["with states"] if r["class"] == "Order"]
states = [r for r in results["with states"] if r["class"].endswith("State")]
print(f"{'v2: methods of Order':44}{line(old)}")
print(f"{'states: methods of Order':44}{line(new_order)}")
print(f"{'states: state classes':44}{line(states)}")
print(f"{'states: Order + state classes':44}{line(new_order + states)}")
print("\nBy state class (mutants; detected A / D):")
by = collections.defaultdict(list)
for r in states:
    by[r["class"]].append(r)
for cls, rows in sorted(by.items(), key=lambda x: -len(x[1])):
    print(f"   {cls:24}{len(rows):4}   {sum(r['A'] for r in rows):3} / {sum(r['D'] for r in rows):3}")
print("\nSurvived oracle D in the state classes:")
alive = [r for r in states if not r["D"]]
for r in alive:
    print(f"   {r['class']}.{r['method']}: {r['mutation'][:120]}")
base = [r for r in alive if r["class"] == "OrderState"]
print(f"total {len(alive)}, of them in the default behaviour of OrderState: {len(base)}")


def size(path, names):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    methods, branches = 0, 0
    for cls in tree.body:
        if isinstance(cls, ast.ClassDef) and (cls.name == "Order" or cls.name.endswith(names)):
            methods += sum(isinstance(f, ast.FunctionDef) for f in cls.body)
            branches += sum(isinstance(x, ast.Compare) for x in ast.walk(cls))
    return methods, branches


for label, path in (("v2", P82 / "delivery.py"), ("states", HERE / "delivery_state.py")):
    methods, comparisons = size(path, ("State",))
    print(f"{label}: methods in Order and states {methods}, comparisons in them {comparisons}, "
          f"file lines {len(path.read_text(encoding='utf-8').splitlines())}")

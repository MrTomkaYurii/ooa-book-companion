"""Завдання 8.3-5. 101 перевірка й мутаційна оцінка реалізації зі станами; порівняння з 8.2.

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
P82 = ROOT / "chapters/ch08/code/p82-uk"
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
print(f"101 перевірка: виконано {total}, не пройдено {len(failed) + len(extra)} {extra or ''}")
assert total == 101 and not failed and not extra

results = {}
for label, source in (("v2 (8.2)", P82 / "delivery.py"), ("зі станами", HERE / "delivery_state.py")):
    out = HERE / "mutants.tmp.json"
    run = subprocess.run([sys.executable, "-I", str(P82 / "mutate.py"), "--src", str(source), "--json", str(out)],
                         capture_output=True, encoding="utf-8", timeout=900)
    assert out.exists(), run.stderr[-800:]
    results[label] = json.loads(out.read_text(encoding="utf-8"))
    out.unlink()
    if label == "зі станами":
        (HERE / "mutate_state.out.txt").write_text(run.stdout, encoding="utf-8", newline="\n")


def line(rows):
    n = len(rows)
    return f"{n:5} " + " ".join(f"{sum(r[o] for r in rows):4} ({100 * sum(r[o] for r in rows) / n:5.1f} %)"
                                for o in "АБВГ") if n else "    0"


print(f"\n{'':44}{'мут.':>5} {'А':>13} {'Б':>13} {'В':>13} {'Г':>13}")
for label, rows in results.items():
    print(f"{label + ': усі':44}{line(rows)}")
old = [r for r in results["v2 (8.2)"] if r["клас"] == "Замовлення"]
new_order = [r for r in results["зі станами"] if r["клас"] == "Замовлення"]
states = [r for r in results["зі станами"] if r["клас"].startswith("Стан")]
print(f"{'v2: методи Замовлення':44}{line(old)}")
print(f"{'стани: методи Замовлення':44}{line(new_order)}")
print(f"{'стани: класи станів':44}{line(states)}")
print(f"{'стани: Замовлення + класи станів':44}{line(new_order + states)}")
print("\nЗа класами станів (мутантів; виявлено А / Г):")
by = collections.defaultdict(list)
for r in states:
    by[r["клас"]].append(r)
for cls, rows in sorted(by.items(), key=lambda x: -len(x[1])):
    print(f"   {cls:24}{len(rows):4}   {sum(r['А'] for r in rows):3} / {sum(r['Г'] for r in rows):3}")
print("\nВцілілі оракулом Г у класах станів:")
alive = [r for r in states if not r["Г"]]
for r in alive:
    print(f"   {r['клас']}.{r['метод']}: {r['мутація'][:120]}")
base = [r for r in alive if r["клас"] == "СтанЗамовлення"]
print(f"усього {len(alive)}, з них у типовій поведінці СтанЗамовлення: {len(base)}")


def size(path, names):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    methods, branches = 0, 0
    for cls in tree.body:
        if isinstance(cls, ast.ClassDef) and (cls.name == "Замовлення" or cls.name.startswith(names)):
            methods += sum(isinstance(f, ast.FunctionDef) for f in cls.body)
            branches += sum(isinstance(x, ast.Compare) for x in ast.walk(cls))
    return methods, branches


for label, path in (("v2", P82 / "delivery.py"), ("стани", HERE / "delivery_state.py")):
    methods, comparisons = size(path, ("Стан",))
    print(f"{label}: методів у Замовлення та станах {methods}, порівнянь у них {comparisons}, "
          f"рядків файлу {len(path.read_text(encoding='utf-8').splitlines())}")

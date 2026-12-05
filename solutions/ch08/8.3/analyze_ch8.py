"""FOR UKRAINIAN TEXT: recorded experiment on the Ukrainian model, prompts and answers.

Перевірка результатів llm_ch8.py за збереженими відповідями (модель не викликається).

  python solutions/ch08/8.3/analyze_ch8.py

1) чутливість до обовʼязків у рядках «Система ->»; 2) скільки повідомлень поза зразком збіглися з v2;
3) чому не накладаються латки 8.3-4; 4) з чим книга порівнювала ремонт умови Г.
"""
import difflib
import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import llm_ch8 as m  # noqa: E402

RUNS = m.RUNS
m.RUNS = Path(tempfile.mkdtemp())          # measure() пише копії .grasp сюди, а не в runs/


def operations(text):
    result, current = {}, None
    for row in text.splitlines():
        if row.startswith("операція "):
            current = row.split()[1]
            result[current] = []
        elif row.startswith(("клас ", "#")):
            current = None
        elif current and row.strip():
            result[current].append(row.strip())
    return result


print("===== 1. Без обовʼязків у рядках «Система ->»")
for name in ("design3-t0.0-s1", "design3-t0.7-s2", "design3-t0.7-s3", "diag-t0.0-s1.before", "diag-t0.0-s1"):
    text = (RUNS / f"{name}.grasp").read_text(encoding="utf-8")
    stripped, count = re.subn(r"(?m)^(\s*Система ->.*?)[ \t]*\[[^\]\n]*\][ \t]*$", r"\1", text)
    only = m.THREE if name.startswith("design3") else None
    print(f"   {name}: таких рядків {count} | {m.line(m.measure(stripped, name, only=only))}")

print("===== 2. Повідомлення 10 операцій поза зразком, що дослівно збігаються з v2 (без рядків «Система»)")
v2 = operations(m.V2)
reference = {x for op, rows in v2.items() if op not in m.THREE for x in rows if not x.startswith("Система")}
for path in sorted(RUNS.glob("sample-*[0-9].grasp")):
    ops = operations(path.read_text(encoding="utf-8"))
    own = [x for op, rows in ops.items() if op not in m.THREE for x in rows if not x.startswith("Система")]
    same = sum(ops.get(op) == v2[op] for op in m.THREE)
    print(f"   {path.stem}: операцій зразка повторено дослівно {same} з 3; інших повідомлень {len(own)}, "
          f"з них як у v2 {sum(x in reference for x in own)} (у v2 їх {len(reference)})")

print("===== 3. Латки 8.3-4: пошук старого тексту кожного фрагмента без урахування порожніх рядків і відступів")
keys = [x.strip() for x in m.llm_refactor.SRC.splitlines() if x.strip()]
for path in sorted(RUNS.glob("patch-*.diff")):
    hunks = re.split(r"(?m)^@@.*$", path.read_text(encoding="utf-8"))[1:]
    missing = []
    for number, hunk in enumerate(hunks, 1):
        old = [x[1:] if x[:1] in (" ", "-") else x for x in hunk.split("\n")[1:] if not x.startswith("+")]
        old = [x.strip() for x in old if x.strip()]
        if not any(keys[k:k + len(old)] == old for k in range(len(keys) - len(old) + 1)):
            missing.append(number)
    print(f"   {path.name}: фрагментів {len(hunks)}, не знайдено в модулі: {missing}")

print("===== 4. Книжковий прогін Г: з чим порівнювати відповідь після ремонту")


def rows_of(content):
    return [x for x in m.book.extract(content).splitlines() if x.strip()]


plain = json.loads((m.P83 / "runs" / "В-t0.0-s1.json").read_text(encoding="utf-8"))
repair = json.loads((m.P83 / "runs" / "Г-t0.0-s1.json").read_text(encoding="utf-8"))
answers = {"окремий прогін В": plain["messages"][2]["content"], "перша відповідь Г": repair["messages"][2]["content"],
           "відповідь Г після ремонту": repair["messages"][-1]["content"]}
print(f"   запити В і Г збігаються: {plain['messages'][:2] == repair['messages'][:2]}")
for name, content in answers.items():
    print(f"   {name}: {m.line(m.measure(m.book.extract(content), 'g'))}")
for a, b in (("окремий прогін В", "перша відповідь Г"), ("перша відповідь Г", "відповідь Г після ремонту")):
    delta = [x for x in difflib.unified_diff(rows_of(answers[a]), rows_of(answers[b]), n=0, lineterm="")
             if x[:1] in "+-" and x[:3] not in ("+++", "---")]
    print(f"   {a} -> {b}: доданих і вилучених рядків {len(delta)}")

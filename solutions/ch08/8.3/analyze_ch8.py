"""Check of the results of llm_ch8.py on the saved answers (the model is not called).

  python solutions/ch08/8.3/analyze_ch8.py

1) sensitivity to responsibilities on "System ->" lines; 2) how many messages outside the sample coincide with v2;
3) why the patches of 8.3-4 do not apply; 4) what section 8.3 compared the repair of condition D with.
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
m.RUNS = Path(tempfile.mkdtemp())          # measure() writes the .grasp copies here, not into runs/


def operations(text):
    result, current = {}, None
    for row in text.splitlines():
        if row.startswith("operation "):
            current = row.split()[1]
            result[current] = []
        elif row.startswith(("class ", "#")):
            current = None
        elif current and row.strip():
            result[current].append(row.strip())
    return result


print("===== 1. Without responsibilities on \"System ->\" lines")
for name in ("design3-t0.0-s1", "design3-t0.7-s2", "design3-t0.7-s3", "diag-t0.0-s1.before", "diag-t0.0-s1"):
    text = (RUNS / f"{name}.grasp").read_text(encoding="utf-8")
    stripped, count = re.subn(r"(?m)^(\s*System ->.*?)[ \t]*\[[^\]\n]*\][ \t]*$", r"\1", text)
    only = m.THREE if name.startswith("design3") else None
    print(f"   {name}: such lines {count} | {m.line(m.measure(stripped, name, only=only))}")

print("===== 2. Messages of the 10 operations outside the sample that coincide verbatim with v2 (without \"System\" lines)")
v2 = operations(m.V2)
reference = {x for op, rows in v2.items() if op not in m.THREE for x in rows if not x.startswith("System")}
for path in sorted(RUNS.glob("sample-*[0-9].grasp")):
    ops = operations(path.read_text(encoding="utf-8"))
    own = [x for op, rows in ops.items() if op not in m.THREE for x in rows if not x.startswith("System")]
    same = sum(ops.get(op) == v2[op] for op in m.THREE)
    print(f"   {path.stem}: sample operations repeated verbatim {same} of 3; other messages {len(own)}, "
          f"of them as in v2 {sum(x in reference for x in own)} (v2 has {len(reference)})")

print("===== 3. Patches of 8.3-4: search for the old text of every hunk ignoring empty lines and indentation")
keys = [x.strip() for x in m.llm_refactor.SRC.splitlines() if x.strip()]
for path in sorted(RUNS.glob("patch-*.diff")):
    hunks = re.split(r"(?m)^@@.*$", path.read_text(encoding="utf-8"))[1:]
    missing = []
    for number, hunk in enumerate(hunks, 1):
        old = [x[1:] if x[:1] in (" ", "-") else x for x in hunk.split("\n")[1:] if not x.startswith("+")]
        old = [x.strip() for x in old if x.strip()]
        if not any(keys[k:k + len(old)] == old for k in range(len(keys) - len(old) + 1)):
            missing.append(number)
    print(f"   {path.name}: hunks {len(hunks)}, not found in the module: {missing}")

print("===== 4. Run D of section 8.3: what to compare the answer after repair with")


def rows_of(content):
    return [x for x in m.book.extract(content).splitlines() if x.strip()]


plain = json.loads((m.P83 / "runs" / "C-t0.0-s1.json").read_text(encoding="utf-8"))
repair = json.loads((m.P83 / "runs" / "D-t0.0-s1.json").read_text(encoding="utf-8"))
answers = {"separate run C": plain["messages"][2]["content"], "first answer of D": repair["messages"][2]["content"],
           "answer of D after repair": repair["messages"][-1]["content"]}
print(f"   prompts of C and D are the same: {plain['messages'][:2] == repair['messages'][:2]}")
for name, content in answers.items():
    print(f"   {name}: {m.line(m.measure(m.book.extract(content), 'g'))}")
for a, b in (("separate run C", "first answer of D"), ("first answer of D", "answer of D after repair")):
    delta = [x for x in difflib.unified_diff(rows_of(answers[a]), rows_of(answers[b]), n=0, lineterm="")
             if x[:1] in "+-" and x[:3] not in ("+++", "---")]
    print(f"   {a} -> {b}: added and removed lines {len(delta)}")

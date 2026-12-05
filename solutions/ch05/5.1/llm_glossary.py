"""Exercise 5.1-5. An LLM rewrites the definitions of glossary v1 in genus-differentia form.

  python solutions/ch05/5.1/llm_glossary.py     - 3 runs (cache in runs/)

The LLM definitions are substituted into a copy of glossary_v1.csv (other fields unchanged) and checked by
glossary_check.py; GR2-GR4 are compared. The substitution principle and preservation of content are assessed by hand:
the table "v1 -> LLM -> the book's v2" is printed for that.
"""
import csv
import io
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from llm import ask, code_block  # noqa: E402

P43, P51 = ROOT / "chapters/ch04/code/p43", ROOT / "chapters/ch05/code/p51"
rows = list(csv.DictReader((P51 / "glossary_v1.csv").open(encoding="utf-8"), delimiter=";"))
v2 = {r["term"]: r["definition"] for r in csv.DictReader((P51 / "glossary_v2.csv").open(encoding="utf-8"), delimiter=";")}
PROMPT = """Rewrite the definitions of the terms of the glossary of a food ordering and delivery platform in
genus-differentia form (genus + distinguishing features). Rules: do not start with "this is", "when" or the term
itself; do not define a term through itself or two terms through each other; no vague words and no "and so on". Do not
change the CONTENT of a concept and add no facts that are not in the current definition.
Answer only with a JSON object {"term": "new definition", ...} in a ``` block.

""" + "\n".join(f"- {r['term']} ({r['kind']}): {r['definition']}" for r in rows)


def check(path):
    out = subprocess.run([sys.executable, str(ROOT / "tools/glossary_check.py"), str(path),
                          str(P43 / "requirements_v4.json"), str(P43 / "uc_specs_v2.md"),
                          str(P43 / "stories_v2.feature"), "--models", str(P51 / "domain_v3.puml"),
                          str(P43 / "order_states_v4.puml")], capture_output=True, encoding="utf-8").stdout
    counts = {m.group(1): int(m.group(2)) for m in re.finditer(r"\] (GR[234]): findings (\d+)", out)}
    lines, take = [], False
    for x in out.splitlines():
        if x.startswith("["):
            take = bool(re.search(r"GR[234]:", x))
        elif take and x.startswith("      "):
            lines.append(x.strip())
    return counts, lines


print("v1:", check(P51 / "glossary_v1.csv")[0])
answers = []
for seed in (1, 2, 3):
    rec = ask(HERE, f"gl_s{seed}", PROMPT, seed=seed)
    new = json.loads(code_block(rec["content"]))
    answers.append(new)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=rows[0].keys(), delimiter=";", lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow(dict(r, definition=str(new.get(r["term"], r["definition"])).replace(";", ",")))
    f = HERE / "runs" / f"gl_s{seed}.csv"
    f.write_text(buf.getvalue(), encoding="utf-8", newline="\n")
    counts, lines = check(f)
    changed = sum(new.get(r["term"], r["definition"]).strip(" .") != r["definition"].strip(" .") for r in rows)
    print(f"run {seed}: {counts}; definitions in the answer {sum(r['term'] in new for r in rows)} of {len(rows)}, changed {changed}")
    for x in lines:
        print("     " + x[:160])
print()
for r in rows:
    t = r["term"]
    print(f"{t}\n   v1:    {r['definition']}")
    for i, a in enumerate(answers, 1):
        print(f"   LLM{i}:  {a.get(t, '-')}")
    print(f"   book:  {v2.get(t, '-')}")

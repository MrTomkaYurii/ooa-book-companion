"""Exercise 5.1-5. Glossary definitions from an LLM.

FOR UKRAINIAN TEXT: the experiment analyses a Ukrainian glossary and Ukrainian project texts, so inputs, rules and output stay Ukrainian.

Завдання 5.1-5. LLM переписує визначення глосарію v1 у родо-видову форму.

  python solutions/ch05/5.1/llm_glossary.py     — 3 прогони (кеш у runs/)

Визначення LLM підставляються в копію glossary_v1.csv (інші поля без змін) і перевіряються
glossary_check.py; порівнюються ДГ2–ДГ4. Принцип заміни й збереження змісту оцінюються вручну —
для цього виводиться таблиця «v1 → LLM → книжкова v2».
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

P43, P51 = ROOT / "chapters/ch04/code/p43-uk", ROOT / "chapters/ch05/code/p51"
rows = list(csv.DictReader((P51 / "glossary_v1.csv").open(encoding="utf-8"), delimiter=";"))
v2 = {r["термін"]: r["визначення"] for r in csv.DictReader((P51 / "glossary_v2.csv").open(encoding="utf-8"), delimiter=";")}
PROMPT = """Перепиши визначення термінів глосарію платформи замовлення та доставки їжі у родо-видовій формі
(рід + відмінні ознаки). Правила: не починай з «це», «коли», з самого терміна; не визначай термін через
нього самого і два терміни один через одного; без нечітких слів і «тощо». Не змінюй ЗМІСТ поняття і не
додавай фактів, яких немає в поточному визначенні.
Відповідь — лише JSON-обʼєкт {"термін": "нове визначення", ...} в блоці ```.

""" + "\n".join(f"- {r['термін']} ({r['вид']}): {r['визначення']}" for r in rows)


def check(path):
    out = subprocess.run([sys.executable, str(ROOT / "tools/glossary_check_uk.py"), str(path),
                          str(P43 / "requirements_v4.json"), str(P43 / "uc_specs_v2.md"),
                          str(P43 / "stories_v2.feature"), "--models", str(P51 / "domain_v3.puml"),
                          str(P43 / "order_states_v4.puml")], capture_output=True, encoding="utf-8").stdout
    counts = {m.group(1): int(m.group(2)) for m in re.finditer(r"\] (ДГ[234]): зауважень (\d+)", out)}
    lines, take = [], False
    for x in out.splitlines():
        if x.startswith("["):
            take = bool(re.search(r"ДГ[234]:", x))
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
        w.writerow(dict(r, визначення=str(new.get(r["термін"], r["визначення"])).replace(";", ",")))
    f = HERE / "runs" / f"gl_s{seed}.csv"
    f.write_text(buf.getvalue(), encoding="utf-8", newline="\n")
    counts, lines = check(f)
    changed = sum(new.get(r["термін"], r["визначення"]).strip(" .") != r["визначення"].strip(" .") for r in rows)
    print(f"прогін {seed}: {counts}; визначень у відповіді {sum(r['термін'] in new for r in rows)} з {len(rows)}, змінено {changed}")
    for x in lines:
        print("     " + x[:160])
print()
for r in rows:
    t = r["термін"]
    print(f"{t}\n   v1:    {r['визначення']}")
    for i, a in enumerate(answers, 1):
        print(f"   LLM{i}:  {a.get(t, '—')}")
    print(f"   книга: {v2.get(t, '—')}")

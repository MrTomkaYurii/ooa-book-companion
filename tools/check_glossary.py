"""Перевірка моделей обмежених контекстів на узгодженість з глосарієм (підрозділ 5.3).

  python -I tools/check_glossary.py <glossary.csv> <model1.puml> [model2.puml ...]

Глосарій: CSV з роздільником «;» і полями контекст;термін;вид;визначення;синоніми (синоніми через кому).
Модель: PlantUML-файл, у якому є рядок-коментар «' context: <назва контексту>».

Перевірки:
  Г1 — кожен класифікатор моделі є терміном глосарію свого контексту;
  Г2 — назва класифікатора не є синонімом (відхиленим варіантом) терміна;
  Г3 — атрибут не має типу-класу з іншого контексту (між контекстами — лише ідентифікатори/значення);
  Г4 — (інформаційно) терміни, що трапляються в кількох контекстах, мають різні визначення.
Код повернення 1 — є порушення Г1–Г3.
"""
import csv
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")
CLASS_RE = re.compile(r'^\s*(class|enum|abstract class)\s+"?([^\s"{<]+)"?')

gloss_path, models = sys.argv[1], sys.argv[2:]
terms = defaultdict(dict)      # контекст -> термін -> рядок
synonyms = defaultdict(dict)   # контекст -> синонім -> термін
for row in csv.DictReader(open(gloss_path, encoding="utf-8"), delimiter=";"):
    terms[row["контекст"]][row["термін"]] = row
    for s in filter(None, (x.strip().lower() for x in row["синоніми"].split(","))):
        synonyms[row["контекст"]][s] = row["термін"]
all_classes = {t: c for c in terms for t, r in terms[c].items() if r["вид"] == "клас"}

problems = []
for path in models:
    text = open(path, encoding="utf-8").read()
    m = re.search(r"^'\s*context:\s*(.+)$", text, flags=re.M)
    if not m:
        problems.append(("—", f"{path}: немає рядка «' context: …»"))
        continue
    ctx = m.group(1).strip()
    current = None
    for line in text.splitlines():
        cm = CLASS_RE.match(line)
        if cm:
            name = cm.group(2)
            if name not in terms[ctx]:
                if name.lower() in synonyms[ctx]:
                    problems.append(("Г2", f"[{ctx}] «{name}» — синонім; у глосарії прийнято «{synonyms[ctx][name.lower()]}»"))
                else:
                    problems.append(("Г1", f"[{ctx}] «{name}» відсутній у глосарії контексту"))
            current = name if line.rstrip().endswith("{") else None
            continue
        if current and line.strip() == "}":
            current = None
            continue
        if current and ":" in line:
            attr, typ = [s.strip() for s in line.split(":", 1)]
            typ = re.sub(r"\[.*\]|\{.*\}", "", typ).strip()
            owner_ctx = all_classes.get(typ)
            if owner_ctx and owner_ctx != ctx:
                problems.append(("Г3", f"[{ctx}] {current}.{attr} : {typ} — пряме посилання на клас контексту «{owner_ctx}»;"
                                       f" використовуйте ідентифікатор або значення"))

print(f"Глосарій: {sum(len(v) for v in terms.values())} термінів у {len(terms)} контекстах; моделей: {len(models)}")
by_term = defaultdict(list)
for c in terms:
    for t, r in terms[c].items():
        by_term[t].append((c, r["визначення"]))
for t, defs in by_term.items():
    if len(defs) > 1:
        same = len({d for _, d in defs}) == 1
        print(f"  [Г4] «{t}» у контекстах {', '.join(c for c, _ in defs)}: "
              + ("однакові визначення — кандидат у спільне ядро" if same else "різні визначення (омонімія — допустимо)"))
if not problems:
    print("Порушень Г1–Г3 не виявлено.")
    sys.exit(0)
print(f"Виявлено порушень: {len(problems)}")
for code, msg in problems:
    print(f"  [{code}] {msg}")
sys.exit(1)

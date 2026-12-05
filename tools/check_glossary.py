"""Checking bounded context models for consistency with the glossary (section 5.3).

  python -I tools/check_glossary.py <glossary.csv> <model1.puml> [model2.puml ...]

Glossary: CSV with the separator ";" and the fields context;term;kind;definition;synonyms (synonyms comma-separated).
Model: a PlantUML file with a comment line "' context: <context name>".

Checks:
  G1 — every classifier of the model is a term of the glossary of its context;
  G2 — a classifier name is not a synonym (rejected variant) of a term;
  G3 — an attribute has no type that is a class of another context (between contexts only identifiers/values);
  G4 — (information) terms occurring in several contexts have different definitions.
Exit code 1 — there are violations of G1–G3.
"""
import csv
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")
CLASS_RE = re.compile(r'^\s*(class|enum|abstract class)\s+"?([^\s"{<]+)"?')

gloss_path, models = sys.argv[1], sys.argv[2:]
terms = defaultdict(dict)      # context -> term -> row
synonyms = defaultdict(dict)   # context -> synonym -> term
for row in csv.DictReader(open(gloss_path, encoding="utf-8"), delimiter=";"):
    terms[row["context"]][row["term"]] = row
    for s in filter(None, (x.strip().lower() for x in row["synonyms"].split(","))):
        synonyms[row["context"]][s] = row["term"]
all_classes = {t: c for c in terms for t, r in terms[c].items() if r["kind"] == "class"}

problems = []
for path in models:
    text = open(path, encoding="utf-8").read()
    m = re.search(r"^'\s*context:\s*(.+)$", text, flags=re.M)
    if not m:
        problems.append(("—", f"{path}: no line \"' context: …\""))
        continue
    ctx = m.group(1).strip()
    current = None
    for line in text.splitlines():
        cm = CLASS_RE.match(line)
        if cm:
            name = cm.group(2)
            if name not in terms[ctx]:
                if name.lower() in synonyms[ctx]:
                    problems.append(("G2", f"[{ctx}] \"{name}\" is a synonym; the glossary uses \"{synonyms[ctx][name.lower()]}\""))
                else:
                    problems.append(("G1", f"[{ctx}] \"{name}\" is absent from the context glossary"))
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
                problems.append(("G3", f"[{ctx}] {current}.{attr} : {typ} — a direct reference to a class of the context \"{owner_ctx}\";"
                                       f" use an identifier or a value"))

print(f"Glossary: {sum(len(v) for v in terms.values())} terms in {len(terms)} contexts; models: {len(models)}")
by_term = defaultdict(list)
for c in terms:
    for t, r in terms[c].items():
        by_term[t].append((c, r["definition"]))
for t, defs in by_term.items():
    if len(defs) > 1:
        same = len({d for _, d in defs}) == 1
        print(f"  [G4] \"{t}\" in contexts {', '.join(c for c, _ in defs)}: "
              + ("identical definitions — a candidate for a shared kernel" if same else "different definitions (homonymy is allowed)"))
if not problems:
    print("No violations of G1–G3 found.")
    sys.exit(0)
print(f"Violations found: {len(problems)}")
for code, msg in problems:
    print(f"  [{code}] {msg}")
sys.exit(1)

"""Перевірка обґрунтованості моделі предметної області текстом вимог — пошук можливих галюцинацій і пропусків (підрозділ 4.4).

  python tools/model_grounding.py <модель.puml> <requirements.json> [<uc_specs.md> <stories.feature> ...] [--glossary csv]

Для кожного класу й атрибута моделі шукає їх основи (перші 4 літери кожної частини назви) у текстах вимог,
специфікацій, історій і глосарію:
  Г1 — клас не згадано в жодному тексті (можлива галюцинація);
  Г2 — атрибут не згадано (можлива галюцинація або знання предметної області поза вимогами);
  Г3 — два класи згадано в одному реченні щонайменше двічі, але асоціації між ними немає (можливий пропуск).
Інструмент не вирішує, чи елемент хибний: він показує, які елементи не мають опори в текстах, — для рецензування.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

W = r"[А-ЯІЇЄҐа-яіїєґʼ']+"


def stem(w, n=4):
    return w.lower()[:n]


def parts(name):
    return [p for p in re.split(r"(?<=[а-яіїєґʼ])(?=[А-ЯІЇЄҐ])", name) if p]


def load_model(path):
    classes, attrs, assoc, cur = [], [], set(), None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        h = re.match(r"\s*class\s+(\S+)\s*(<<[^>]+>>)?\s*\{", line)
        if h:
            cur = h.group(1)
            if not h.group(2):
                classes.append(cur)
            continue
        if re.match(r"\s*(enum|class)\s", line) or line.strip() == "}":
            cur = None if line.strip() == "}" or "enum" in line else cur
            continue
        if cur and cur in classes:
            a = re.match(r"\s*[+\-#~]?/?(" + W + r")\s*[:(]", line)
            if a:
                attrs.append((cur, a.group(1)))
        r = re.match(r'\s*(\S+)\s+(?:"[^"]*"\s+)?[*o]?[-.]+[*o>]?\s+(?:"[^"]*"\s+)?(\S+)', line)
        if r and not line.strip().startswith("'"):
            assoc.add(frozenset((r.group(1), r.group(2))))
    return classes, attrs, assoc


def corpus(paths, req):
    sents = [r["текст"] for r in req["вимоги_зацікавлених_сторін"] + req["системні_вимоги"]]
    for p in paths:
        txt = Path(p).read_text(encoding="utf-8")
        sents += [s for s in re.split(r"[.\n;]", txt) if s.strip()]
    return sents


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    gl = None
    if "--glossary" in a:
        i = a.index("--glossary")
        gl = a[i + 1]
        del a[i:i + 2]
    model, req_p, *texts = a
    req = json.loads(Path(req_p).read_text(encoding="utf-8"))
    classes, attrs, assoc = load_model(model)
    sents = corpus(texts, req)
    if gl:
        sents += [ln.replace(";", " ") for ln in Path(gl).read_text(encoding="utf-8").splitlines()[1:]]
    stems_in = [{stem(w) for w in re.findall(W, s)} for s in sents]
    allst = set().union(*stems_in)
    issues = Counter()
    print(f"Модель: {Path(model).name}; класів {len(classes)}, атрибутів {len(attrs)}, асоціацій {len(assoc)}; "
          f"речень у текстах {len(sents)}")
    print("Г1 класи без опори в текстах:")
    for c in classes:
        if not all(stem(p) in allst for p in parts(c)):
            print(f"   [НІ ] {c}")
            issues["Г1"] += 1
    print("Г2 атрибути без опори в текстах:")
    for c, at in attrs:
        if not all(stem(p) in allst for p in parts(at)):
            print(f"   [НІ ] {c}.{at}")
            issues["Г2"] += 1
    print("Г3 класи, що двічі і більше трапляються в одному реченні, без асоціації:")
    co = Counter()
    for st in stems_in:
        present = [c for c in classes if all(stem(p) in st for p in parts(c))]
        for i in range(len(present)):
            for j in range(i + 1, len(present)):
                co[frozenset((present[i], present[j]))] += 1
    nbr = {c: {d for p in assoc for d in p if c in p and d != c} for c in classes}
    indirect = []
    for pair, n in co.most_common():
        if n >= 2 and pair not in assoc and len(pair) == 2:
            x, y = sorted(pair)
            if x in y or y in x:
                continue
            via = nbr.get(x, set()) & nbr.get(y, set())
            if via:
                indirect.append(f"{x} — {y} (через {', '.join(sorted(via))})")
                continue
            print(f"   [?  ] {x} — {y}: спільних речень {n}")
            issues["Г3"] += 1
    if indirect:
        print("   опосередковані зв'язки (не зауваження): " + "; ".join(indirect))
    print(f"Підсумок: Г1 — {issues['Г1']}, Г2 — {issues['Г2']}, Г3 — {issues['Г3']}")


if __name__ == "__main__":
    main()

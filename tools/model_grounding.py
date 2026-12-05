"""Checking that a domain model is grounded in the requirements text — a search for possible hallucinations and
omissions (section 4.4).

  python tools/model_grounding.py <model.puml> <requirements.json> [<uc_specs.md> <stories.feature> ...] [--glossary csv]

For every class and attribute of the model it looks for their stems (first 4 letters of each part of the name) in the
texts of requirements, specifications, stories and the glossary:
  G1 — the class is not mentioned in any text (possible hallucination);
  G2 — the attribute is not mentioned (possible hallucination or domain knowledge outside the requirements);
  G3 — two classes occur in one sentence at least twice but have no association (possible omission).
The tool does not decide whether an element is wrong: it shows which elements have no support, for review.
FOR UKRAINIAN TEXT. The experiment of the book is run on the Ukrainian model and texts, so names are split and stemmed as Ukrainian.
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
    print(f"Model: {Path(model).name}; classes {len(classes)}, attributes {len(attrs)}, associations {len(assoc)}; "
          f"sentences in the texts {len(sents)}")
    print("G1 classes unsupported by the texts:")
    for c in classes:
        if not all(stem(p) in allst for p in parts(c)):
            print(f"   [NO ] {c}")
            issues["G1"] += 1
    print("G2 attributes unsupported by the texts:")
    for c, at in attrs:
        if not all(stem(p) in allst for p in parts(at)):
            print(f"   [NO ] {c}.{at}")
            issues["G2"] += 1
    print("G3 classes occurring twice or more in one sentence, without an association:")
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
                indirect.append(f"{x} — {y} (via {', '.join(sorted(via))})")
                continue
            print(f"   [?  ] {x} — {y}: shared sentences {n}")
            issues["G3"] += 1
    if indirect:
        print("   indirect links (not findings): " + "; ".join(indirect))
    print(f"Summary: G1 — {issues['G1']}, G2 — {issues['G2']}, G3 — {issues['G3']}")


if __name__ == "__main__":
    main()

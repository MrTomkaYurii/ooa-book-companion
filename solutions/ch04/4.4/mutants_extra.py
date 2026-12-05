"""Exercises 4.4-3 and 4.4-5. Three new mutants, a synonym oracle (M10) and rules for the undetected ones.

  python solutions/ch04/4.4/mutants_extra.py

Oracles of the book: check_domain_model.py (A1–A5), model_grounding.py (G1–G3).
New rules:
  R1 generalisation without own features: a subclass without own attributes and associations, or one whose pair with
     the superclass is already linked by an association;
  R2 "existence of the part": a new composition A *-- B is a reason to check the life cycle (a signal, not an error);
  R3 two or more associations between the same pair of classes: check whether these are different roles;
  G4 glossary synonyms: a class name coincides with a synonym of a term rather than with the term itself.
"""
import csv
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from check_domain_model import check, parse  # noqa: E402

P43 = ROOT / "chapters/ch04/code/p43"
GOLD = ROOT / "chapters/ch02/code/p23/models/domain_v2.puml"
GLOSSARY = ROOT / "chapters/ch05/glossary_delivery_platform.csv"
TEXTS = [P43 / "requirements_v4.json", P43 / "uc_specs_v2.md", P43 / "stories_v2.feature"]
OUT = HERE / "mutants"
OUT.mkdir(exist_ok=True)


def grounding(path):
    g = subprocess.run([sys.executable, str(ROOT / "tools/model_grounding.py"), str(path), *map(str, TEXTS),
                        "--glossary", str(GLOSSARY)], capture_output=True, encoding="utf-8").stdout
    return tuple(map(int, re.search(r"G1 — (\d+), G2 — (\d+), G3 — (\d+)", g).groups()))


def raw_links(path):
    """All links of the text: (left, multiplicity, arrow, multiplicity, right)."""
    rx = re.compile(r'^\s*([^\s"\']+)\s+(?:"([^"]*)"\s+)?([<*o|]*[-.]+[*o|>]*)\s+(?:"([^"]*)"\s+)?([^\s":]+)')
    return [m.groups() for line in path.read_text(encoding="utf-8").splitlines() if (m := rx.match(line))
            and "[hidden]" not in line]


def rule_generalization(path):
    classes, _k, members, assocs = parse(path)
    found = []
    for left, _m1, arrow, _m2, right in raw_links(path):
        if "<|" in arrow or "|>" in arrow:
            parent, child = (left, right) if arrow.startswith("<|") else (right, left)
            own_attr = bool(members.get(child))
            own_assoc = any(child in (a[0], a[4]) and "|" not in a[2] for a in assocs)
            if not own_attr and not own_assoc:
                found.append(f"R1 «{child}» is a subclass of «{parent}» without own attributes and associations")
            elif not own_attr:
                found.append(f"R1 «{child}» is a subclass of «{parent}» without own attributes (associations only)")
    return found


def rule_new_composition(path, baseline):
    now = {(a, b) for a, _1, arrow, _2, b in raw_links(path) if arrow.startswith("*")}
    base = {(a, b) for a, _1, arrow, _2, b in raw_links(baseline) if arrow.startswith("*")}
    return [f"R2 new composition {a} *-- {b}: confirm that {b} does not exist without {a}" for a, b in sorted(now - base)]


def rule_double(path):
    c = Counter(frozenset((a, b)) for a, _1, arrow, _2, b in raw_links(path) if "|" not in arrow)
    return [f"R3 associations between {' and '.join(sorted(p))}: {n}" for p, n in c.items() if n > 1]


def rule_synonyms(path):
    rows = list(csv.DictReader(GLOSSARY.open(encoding="utf-8"), delimiter=";"))
    terms = {r["term"].lower() for r in rows}
    norm = lambda s: s.lower().strip()
    synonyms = {}
    for r in rows:
        for s in (r["synonyms"] or "").split(","):
            if norm(s) and norm(s) not in {norm(t) for t in terms}:
                synonyms.setdefault(norm(s), []).append(f"{r['term']} ({r['context']})")
    classes, *_ = parse(path)
    return [f"G4 class «{c}» is a synonym of the term {', '.join(synonyms[norm(c)])}" for c in classes if norm(c) in synonyms]


def requirement_stems():
    data = json.loads(TEXTS[0].read_text(encoding="utf-8"))
    text = " ".join(r["text"] for r in data["stakeholder_requirements"] + data["system_requirements"])
    return {w[:4] for w in re.findall(r"[a-z]+", text.lower())}


def rule_synonyms_refined(path):
    """G4u: a glossary synonym that the requirements themselves do not use (otherwise it is a term of another context)."""
    used = requirement_stems()
    return [x.replace("G4", "G4u", 1) for x in rule_synonyms(path)
            if re.search(r"class «(.+?)»", x).group(1).lower()[:4] not in used]


def swap(text, old, new):
    assert old in text, old
    return text.replace(old, new, 1)


src = GOLD.read_text(encoding="utf-8")
MUTANTS = [
    ("M11", "false generalisation Courier --|> Customer",
     lambda t: swap(t, "@enduml", "Customer <|-- Courier\n@enduml")),
    ("M12", "composition instead of the association Customer *-- Order",
     lambda t: swap(t, 'Customer "1" -- "0..*" Order', 'Customer "1" *-- "0..*" Order')),
    ("M13", "double association Order — Merchant",
     lambda t: swap(t, "@enduml", 'Order "0..*" -- "1" Merchant : fulfils\n@enduml')),
    ("M10", "synonym instead of the term: Driver instead of Courier", lambda t: t.replace("Courier", "Driver")),
]

base_a, base_g = len(check(GOLD)[2]), grounding(GOLD)
rules = {"R1": rule_generalization, "R2": lambda p: rule_new_composition(p, GOLD), "R3": rule_double, "G4": rule_synonyms,
         "G4u": rule_synonyms_refined}
print(f"Reference: A1–A5 — {base_a}; G1/G2/G3 — {base_g}; hits of the new rules on the reference: "
      + str({k: len(f(GOLD)) for k, f in rules.items()}))
for code, title, mutate in MUTANTS:
    p = OUT / f"{code}.puml"
    p.write_text(mutate(src), encoding="utf-8", newline="\n")
    a, g = len(check(p)[2]), grounding(p)
    book = []
    if a > base_a:
        book.append("structure")
    if g[0] > base_g[0] or g[1] > base_g[1]:
        book.append("grounding")
    if g[2] > base_g[2]:
        book.append("missing link")
    new = [x for f in rules.values() for x in f(p)]
    print(f"{code} {title}\n   oracles of the book: {', '.join(book) or 'NOT DETECTED'} (A={a}, G={g})")
    for x in new:
        print("   " + x)
    if not new:
        print("   new rules: silent")

print("G4 on other models of the case:")
for p in (ROOT / "chapters/ch05/code/p51/domain_v3.puml", ROOT / "chapters/ch05/code/p54/domain_v4.puml"):
    print(f"   {p.name}: G4 — {len(rule_synonyms(p))}, G4u — {len(rule_synonyms_refined(p))}")

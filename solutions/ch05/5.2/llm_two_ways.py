"""Exercise 5.2-4. A model from the description of 5.2.4: a single prompt versus the staged template of listing 5.7.

  python solutions/ch05/5.2/llm_two_ways.py     - 3 runs per way (cache in runs/)

Both ways get the same input: only the textual description (the glossary is not added because it already contains the
class names of the reference). Reference: figure 5.1. Matching by names ignoring apostrophes and case; an attribute is a
pair (class, name); an association is an unordered pair of classes. Type classes and enumerations are not counted.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from check_domain_model import check, parse  # noqa: E402
from llm import ask, code_block  # noqa: E402
from model_diff import ATTR_RE  # noqa: E402

GOLD = ROOT / "chapters/ch05/figures/fig5_1_domain_model.puml"
DESCRIPTION = (HERE / "description.txt").read_text(encoding="utf-8").strip()

COMMON = "The result is a PlantUML class diagram; associations in the form Class1 \"1\" -- \"0..*\" Class2 : name >. " \
         "Answer with code only in a single ``` block."
SINGLE = f"Build a domain model (UML 2.5.1, analysis level) from the description.\n{COMMON}\n\nDescription:\n{DESCRIPTION}"
STEP1 = f"""Role: you are an analyst building a UML 2.5.1 domain model (analysis level).
Scenarios: {DESCRIPTION}
Task: name only the conceptual classes (no more than 10).
Constraints: names only from the text; no screens, databases or services; for each class give the sentence it follows from."""
STEP2 = """Add attributes to the agreed classes.
Constraints: types Integer, String, Boolean, Real or declared "dataType"; closed value sets are "enumeration",
not String and not subclasses; no operations, visibility or attributes with the Id suffix; mark derived attributes with /."""
STEP3 = """Define the associations between the classes and return the full model in PlantUML.
Constraints: every association has a verb name with > or <, multiplicities at both ends; for every multiplicity with a
lower bound 0 name the scenario; composition (*--) only with a shared life cycle; no navigability arrows.
""" + COMMON


def staged(seed):
    history = ""
    for i, step in enumerate((STEP1, STEP2, STEP3), 1):
        prompt = step if i == 1 else f"Previous results:\n{history}\n\nDescription:\n{DESCRIPTION}\n\n{step}"
        rec = ask(HERE, f"staged_s{seed}_step{i}", prompt, seed=seed, temperature=0.3)
        history += f"\n--- Request {i} ---\n{rec['content']}\n"
    final = code_block(rec["content"])
    path = HERE / "runs" / f"staged_s{seed}.puml"
    path.write_text(final, encoding="utf-8", newline="\n")
    problems = check(path)[2]
    if problems:   # request 3': fix by the validator report
        report = "\n".join(f"[{c}] {t}" for c, t in problems)
        rec = ask(HERE, f"staged_s{seed}_fix", f"Model:\n{final}\nThe validator returned violations:\n{report}\n"
                  f"Fix only the listed elements; do not change the rest of the model.\n{COMMON}", seed=seed, temperature=0.3)
        path.write_text(code_block(rec["content"]), encoding="utf-8", newline="\n")
    return path, len(problems)


def single(seed):
    rec = ask(HERE, f"single_s{seed}", SINGLE, seed=seed, temperature=0.3)
    path = HERE / "runs" / f"single_s{seed}.puml"
    path.write_text(code_block(rec["content"]), encoding="utf-8", newline="\n")
    return path, None


norm = lambda s: s.lower().replace("'", "").replace("ʼ", "").replace("’", "")


def elements(path):
    classes, kinds, members, assocs = parse(path)
    domain = {c for c in classes if kinds[c] not in ("enum", "enumeration", "dataType")}
    cls = {norm(c) for c in domain}
    attrs = {(norm(c), norm(a.group(2))) for c in domain for m in members[c]
             if (a := ATTR_RE.match(m.lstrip("+-#~ ")))}
    links = {frozenset((norm(a[0]), norm(a[4]))) for a in assocs if a[0] in domain and a[4] in domain}
    return cls, attrs, links


def prf(found, gold):
    tp = len(found & gold)
    p, r = tp / len(found) if found else 0, tp / len(gold) if gold else 0
    return p, r, 2 * p * r / (p + r) if p + r else 0


if __name__ == "__main__":
    gold = elements(GOLD)
    print(f"Reference: classes {len(gold[0])}, attributes {len(gold[1])}, associations {len(gold[2])}")
    print(f"{'run':<12}" + "".join(f"{k + ' P/R/F1':<22}" for k in ("classes", "attributes", "associations")) + "A1-A5")
    for title, fn in (("single", single), ("staged", staged)):
        sums = [0, 0, 0]
        for seed in (1, 2, 3):
            path, before = fn(seed)
            cells = [prf(f, g) for f, g in zip(elements(path), gold)]
            sums = [s + c[2] for s, c in zip(sums, cells)]
            note = "" if before is None else f" (before the fix {before})"
            print(f"{title + ' ' + str(seed):<12}" + "".join(f"{f'{p:.2f}/{r:.2f}/{f:.2f}':<22}" for p, r, f in cells)
                  + f"{len(check(path)[2])}{note}")
        print(f"{title + ' mean F1':<12} " + "; ".join(f"{s / 3:.2f}" for s in sums))

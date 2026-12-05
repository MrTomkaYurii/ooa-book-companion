"""Exercise 4.4-1. A domain model from an LLM with a repair loop driven by oracles.

  python solutions/ch04/4.4/llm_domain.py     - 3 runs, up to 3 repair iterations (cache in runs/)

Oracles: tools/check_domain_model.py (A1-A5) and tools/model_grounding.py (G1-G3, with the glossary).
The repair stops when A1-A5 and G1 have no remarks and G2, G3 are not worse than for the reference.
At the end the model is compared with domain_v2.puml by the error types of table 4.40.
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
import json  # noqa: E402

from check_domain_model import check, parse  # noqa: E402
from llm import ask, code_block  # noqa: E402
from model_diff import ATTR_RE, bounds  # noqa: E402

P43 = ROOT / "chapters/ch04/code/p43"
GOLD = ROOT / "chapters/ch02/code/p23/models/domain_v2.puml"
GLOSSARY = ROOT / "chapters/ch05/glossary_delivery_platform.csv"
TEXTS = [P43 / "requirements_v4.json", P43 / "uc_specs_v2.md", P43 / "stories_v2.feature"]
req = json.loads(TEXTS[0].read_text(encoding="utf-8"))

BASE = f"""ROLE: You are an analyst building a domain model (analysis level, UML 2.5.1) for a food delivery platform.
INPUT:
1. Glossary (the terms are mandatory class names; synonyms are forbidden):
{GLOSSARY.read_text(encoding='utf-8')}
2. System requirements with identifiers:
{chr(10).join(r['id'] + ': ' + r['text'] for r in req['system_requirements'])}
3. Use case specifications (steps with events in {{}}):
{TEXTS[1].read_text(encoding='utf-8')}
TASK (do it in subtasks):
A. List the classes. For each give the requirements that justify it (as a PlantUML comment with an apostrophe).
B. For each class list the attributes with types from the set {{Integer, String, Boolean, Real, Money, Address, DateTime}}.
C. List the associations with names and multiplicities at both ends; composition only for parts of a whole.
CONSTRAINTS:
- no operations, visibility, navigability or foreign keys (...Id);
- the type of an attribute cannot be a class of the model, use an association;
- declare the types Money, Address, DateTime as class with the <<dataType>> mark;
- do not invent classes that are not in the glossary and the requirements.
OUTPUT FORMAT: only PlantUML code between @startuml and @enduml; associations in the form
Class1 "1" -- "0..*" Class2 : name"""


def oracles(path):
    a = subprocess.run([sys.executable, str(ROOT / "tools/check_domain_model.py"), str(path)], capture_output=True,
                       encoding="utf-8").stdout
    g = subprocess.run([sys.executable, str(ROOT / "tools/model_grounding.py"), str(path), *map(str, TEXTS),
                        "--glossary", str(GLOSSARY)], capture_output=True, encoding="utf-8").stdout
    structural = len(check(path)[2])
    m = re.search(r"G1 — (\d+), G2 — (\d+), G3 — (\d+)", g)
    return structural, tuple(map(int, m.groups())), a, g


def generate(seed):
    previous, history = None, []
    for iteration in range(4):
        prompt = BASE
        if previous:
            prompt += ("\n\nPREVIOUS VERSION:\n" + previous[0] + "\nFEEDBACK: remarks of the oracles:\n"
                       + previous[1] + "\nFix only the listed elements, leave the rest unchanged.")
        rec = ask(HERE, f"domain_s{seed}_i{iteration}", prompt, seed=seed, temperature=0.3)
        path = HERE / "runs" / f"domain_s{seed}_i{iteration}.puml"
        path.write_text(code_block(rec["content"]), encoding="utf-8", newline="\n")
        structural, ground, a_out, g_out = oracles(path)
        history.append((iteration, structural, ground, len(parse(path)[0]), len(parse(path)[1])))
        if structural == 0 and ground[0] == 0 and ground[1] <= 3 and ground[2] <= 4 and len(parse(path)[0]) > 0:
            break
        previous = (path.read_text(encoding="utf-8"), a_out.split("\n", 2)[-1] + "\n" + g_out.split("\n", 1)[-1])
    return path, history


def shape(path):
    classes, kinds, members, assocs = parse(path)
    domain = {c for c in classes if kinds[c] not in ("enum", "dataType", "enumeration")}
    attrs = set()
    for c in domain:
        for m in members[c]:
            a = ATTR_RE.match(m.lstrip("+-#~ "))
            if a:
                attrs.add((c, a.group(2)))
    links = {}
    for left, m1, _arrow, m2, right, _n in assocs:
        links[frozenset((left, right))] = {left: bounds(m1 or "1"), right: bounds(m2 or "1")}
    return domain, attrs, links


def compare(path):
    gc, ga, gl = shape(GOLD)
    mc, ma, ml = shape(path)
    wrong = [p for p in set(gl) & set(ml) if gl[p] != ml[p]]
    problems = check(path)[2]
    names = lambda pairs: "; ".join(sorted("—".join(sorted(p)) for p in pairs)) or "none"
    print(f"   classes: matched {len(gc & mc)} of {len(gc)}; missing (PE2): {', '.join(sorted(gc - mc)) or 'none'}; "
          f"extra (PE1/E9): {', '.join(sorted(mc - gc)) or 'none'}")
    print(f"   class attributes: matched {len(ga & ma)} of {len(ga)}; extra {len(ma - ga)}")
    print(f"   associations by class pairs: matched {len(set(gl) & set(ml))} of {len(gl)}")
    print(f"      missing (PE3): {names(set(gl) - set(ml))}")
    print(f"      extra (PE3): {names(set(ml) - set(gl))}")
    print(f"   wrong multiplicity among common pairs (PE4): {len(wrong)}: {names(wrong)}")
    print(f"   structural violations (PE5-PE7): {len(problems)}"
          + "".join(f"\n      [{c}] {t}" for c, t in problems[:6]))


if __name__ == "__main__":
    for seed in (1, 2, 3):
        path, history = generate(seed)
        print(f"== run {seed}")
        for iteration, structural, ground, n, na in history:
            print(f"   iteration {iteration}: classifiers {n}, associations {na}; A1-A5: {structural}; "
                  f"G1/G2/G3: {ground[0]}/{ground[1]}/{ground[2]}")
        compare(path)

"""Exercise 5.1-6. GR9 candidates without the function words of the templates.

  python solutions/ch05/5.1/dg9.py

Instead of a manual stop list, the MARKUP of the templates is removed from the texts before counting: names of
specification sections, standard ending phrases of extensions, story and Gherkin keywords. There is a natural
"right answer" for the evaluation: a candidate for glossary v1 is useful if the word became a term (or part of
a term) in the book glossary v2.
"""
import csv
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from glossary_check import stems_of  # noqa: E402

P43, P51 = ROOT / "chapters/ch04/code/p43", ROOT / "chapters/ch05/code/p51"
BOILERPLATE = [
    r"^(Level|Primary actor|Stakeholders and interests|Preconditions|Minimal guarantees|Success guarantees?|"
    r"Trigger|Main success scenario|Main scenario|Extensions|Requirements):",
    r"user goal|subfunction",
    r"The scenario (returns to step \d+|ends in (success|failure))",
    r"^\s*(Feature|Use case|Scenario):",
    r"\brequirements:|I want( to)?,?|, so that\b",
    r"^\s*(Given|When|Then|And the action is performed|And)\b",
    r"^\s*#.*$",
]


def clean(path):
    text = Path(path).read_text(encoding="utf-8")
    for rx in BOILERPLATE:
        text = re.sub(rx, " ", text, flags=re.M)
    out = Path(tempfile.mkdtemp()) / Path(path).name
    out.write_text(text, encoding="utf-8")
    return out


def candidates(glossary, texts):
    r = subprocess.run([sys.executable, str(ROOT / "tools/glossary_check.py"), str(glossary),
                        str(P43 / "requirements_v4.json"), *map(str, texts), "--models",
                        str(P51 / "domain_v3.puml"), str(P43 / "order_states_v4.puml")],
                       capture_output=True, encoding="utf-8")
    line = next(x for x in r.stdout.splitlines() if "GR9" in x)
    return [(a, int(b)) for a, b in re.findall(r"([\wʼ']+)… \((\d+)\)", line)]


def terms(path):
    return {r["term"] for r in csv.DictReader(path.open(encoding="utf-8"), delimiter=";")}


v1, v2 = terms(P51 / "glossary_v1.csv"), terms(P51 / "glossary_v2.csv")
new_stems = {s[:4] for t in v2 - v1 for s in stems_of(t)}
raw = [P43 / "uc_specs_v2.md", P43 / "stories_v2.feature"]
cleaned = [clean(x) for x in raw]
print(f"Terms added in v2: {len(v2 - v1)}")
for version in ("v1", "v2"):
    print(f"== glossary {version}")
    for label, texts in (("original", raw), ("without template markup", cleaned)):
        c = candidates(P51 / f"glossary_{version}.csv", texts)
        line = ", ".join(f"{s}… ({n}){'*' if version == 'v1' and s[:4] in new_stems else ''}" for s, n in c)
        print(f"   {label:<24}candidates {len(c):>2}: {line}")
        if version == "v1":
            good = [s for s, _ in c if s[:4] in new_stems]
            print(f"   {'':<24}useful (*, became v2 terms): {len(good)} of {len(c)} "
                  f"({100 * len(good) / max(len(c), 1):.0f} %)")

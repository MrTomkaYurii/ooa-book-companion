"""Bibliometric analysis of the book's article corpus: UML diagram kinds, notations and the share of LLMs by year.

Usage:  python tools/corpus_stats.py [--json out.json]

Sources: articles/metadata.json (title + abstract of every paper of the corpus) and articles/_text/<code>.txt
(full texts, where present). A paper "mentions" a diagram kind if the pattern occurs in the title
or abstract (level "focus") or at least 3 times in the full text (level "use").
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# The article corpus is not published with the repository (copyright of the PDFs): variable OOA_ARTICLES,
# otherwise articles/ in the repository or next to it (the layout of the book's working project).
import os  # noqa: E402
ART = Path(os.environ.get("OOA_ARTICLES") or next((p for p in (ROOT / "articles", ROOT.parent / "articles")
                                                   if (p / "metadata.json").exists()), ROOT / "articles"))

DIAGRAMS = {
    "class": r"class[- ]diagram|class model|domain model",
    "sequence": r"sequence[- ]diagram",
    "use case": r"use[- ]case[- ]diagram|use[- ]case model",
    "state machine": r"state[- ]machine|statechart|state diagram",
    "activity": r"activity[- ]diagram",
    "component/deployment": r"component[- ]diagram|deployment[- ]diagram",
    "object": r"object[- ]diagram",
    "package": r"package[- ]diagram",
}
NOTATIONS = {
    "PlantUML": r"plantuml",
    "Mermaid": r"mermaid",
    "XMI": r"\bxmi\b",
    "Ecore/EMF": r"\becore\b|\bemf\b",
    "OCL": r"\bocl\b|object constraint language",
    "SysML": r"sysml",
}
LLM = r"\bllms?\b|large language model|gpt-?\d|chatgpt|\bcodex\b"


def count(pattern, text):
    return len(re.findall(pattern, text, flags=re.I))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    meta = json.load(open(ART / "metadata.json", encoding="utf-8"))
    items = meta if isinstance(meta, list) else list(meta.values())
    n = len(items)
    focus, use = Counter(), Counter()
    nfocus, nuse = Counter(), Counter()
    by_year = defaultdict(lambda: [0, 0])
    with_text = 0
    for x in items:
        head = f"{x.get('title', '')} {x.get('abstract', '')}"
        tpath = ART / "_text" / f"{x['code']}.txt"
        full = tpath.read_text(encoding="utf-8", errors="ignore") if tpath.exists() else ""
        with_text += bool(full)
        for k, p in DIAGRAMS.items():
            focus[k] += count(p, head) > 0
            use[k] += count(p, full) >= 3 or count(p, head) > 0
        for k, p in NOTATIONS.items():
            nfocus[k] += count(p, head) > 0
            nuse[k] += count(p, full) >= 3 or count(p, head) > 0
        y = int(x.get("year") or 0)
        by_year[y][0] += 1
        by_year[y][1] += count(LLM, head) > 0

    print(f"Papers in the corpus: {n}; with full text: {with_text}")
    print("\n1. UML diagram kinds (number of papers)")
    print(f"{'Diagram kind':<26}{'in title/abstract':>18}{'in the paper':>17}")
    for k in DIAGRAMS:
        print(f"{k:<26}{focus[k]:>18}{use[k]:>17}")
    print("\n2. Notations and formats (number of papers)")
    print(f"{'Notation':<26}{'in title/abstract':>18}{'in the paper':>17}")
    for k in NOTATIONS:
        print(f"{k:<26}{nfocus[k]:>18}{nuse[k]:>17}")
    print("\n3. Papers about LLMs by year (by title and abstract)")
    print(f"{'Year':<6}{'papers':>7}{'LLM':>7}{'share':>9}")
    for y in sorted(by_year):
        t, l = by_year[y]
        print(f"{y:<6}{t:>7}{l:>7}{l / t * 100:>8.0f} %")
    if "--json" in sys.argv:
        out = sys.argv[sys.argv.index("--json") + 1]
        json.dump({"n": n, "focus": focus, "use": use, "nfocus": nfocus, "nuse": nuse,
                   "by_year": {str(k): v for k, v in by_year.items()}},
                  open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()

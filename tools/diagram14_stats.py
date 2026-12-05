"""Mentions of the 14 UML 2.5.1 diagram kinds in the article corpus of the book (section 3.1).

  python tools/diagram14_stats.py [--json out.json]

The method is that of corpus_stats.py (section 2.2): "focus" means the term is in the title or abstract;
"use" means in the title or abstract, or at least 3 times in the full text.
"""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# The article corpus is not published with the repository: OOA_ARTICLES, else articles/ in or next to the repository
ART = Path(os.environ.get("OOA_ARTICLES") or next((p for p in (ROOT / "articles", ROOT.parent / "articles")
                                                   if (p / "metadata.json").exists()), ROOT / "articles"))
KINDS = [  # (kind, group, pattern)
    ("class", "structure", r"class[- ]diagram|class model|domain model"),
    ("object", "structure", r"object[- ]diagram"),
    ("package", "structure", r"package[- ]diagram"),
    ("component", "structure", r"component[- ]diagram"),
    ("composite structure", "structure", r"composite[- ]structure"),
    ("deployment", "structure", r"deployment[- ]diagram"),
    ("profile", "structure", r"profile[- ]diagram|uml profile"),
    ("use case", "behavior", r"use[- ]case[- ]diagram|use[- ]case model"),
    ("activity", "behavior", r"activity[- ]diagram"),
    ("state machine", "behavior", r"state[- ]machine|statechart|state diagram"),
    ("sequence", "interaction", r"sequence[- ]diagram"),
    ("communication", "interaction", r"communication[- ]diagram|collaboration[- ]diagram"),
    ("interaction overview", "interaction", r"interaction[- ]overview"),
    ("timing", "interaction", r"timing[- ]diagram"),
]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    meta = json.load(open(ART / "metadata.json", encoding="utf-8"))
    items = meta if isinstance(meta, list) else list(meta.values())
    res = []
    for name, group, pat in KINDS:
        focus = use = 0
        for a in items:
            head = f"{a.get('title', '')} {a.get('abstract', '')}"
            f = bool(re.search(pat, head, re.I))
            txt = ART / "_text" / f"{a.get('code')}.txt"
            full = len(re.findall(pat, txt.read_text(encoding="utf-8", errors="ignore"), re.I)) if txt.exists() else 0
            focus += f
            use += f or full >= 3
        res.append({"kind": name, "group": group, "focus": focus, "use": use})
    print(f"Works in the corpus: {len(items)}")
    print(f"{'Diagram kind':<24}{'group':<12}{'in title/abstract':>18}{'in the work':>17}")
    for r in res:
        print(f"{r['kind']:<24}{r['group']:<12}{r['focus']:>18}{r['use']:>17}")
    zero = [r["kind"] for r in res if r["use"] == 0]
    print(f"Kinds without a single work (level "use"): {len(zero)}" + (f" — {', '.join(zero)}" if zero else ""))
    if "--json" in sys.argv:
        json.dump(res, open(sys.argv[sys.argv.index("--json") + 1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()

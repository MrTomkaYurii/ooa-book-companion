"""Exercise 3.1-5. Mentions of the 14 diagram kinds, separately for works on LLMs and the others.

  python solutions/ch03/3.1/diagram14_llm_split.py

A work is "about LLMs" if the LLM pattern of corpus_stats.py occurs in its title or abstract; the "focus"
and "use" levels are those of tools/diagram14_stats.py.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from corpus_stats import LLM  # noqa: E402
from diagram14_stats import ART, KINDS  # noqa: E402

meta = json.load(open(ART / "metadata.json", encoding="utf-8"))
items = meta if isinstance(meta, list) else list(meta.values())
groups = {True: [], False: []}
for a in items:
    head = f"{a.get('title', '')} {a.get('abstract', '')}"
    txt = ART / "_text" / f"{a.get('code')}.txt"
    groups[bool(re.search(LLM, head, re.I))].append((head, txt.read_text(encoding="utf-8", errors="ignore") if txt.exists() else ""))

n1, n0 = len(groups[True]), len(groups[False])
print(f"Works: {len(items)}; about LLMs: {n1}; others: {n0}")
print(f"{'Diagram kind':<24}{'LLM, focus':>12}{'LLM, use':>13}{'%':>5}{'other, focus':>13}{'other, use':>14}{'%':>5}{'diff., pp':>15}")
for name, _group, pat in KINDS:
    row = []
    for g in (True, False):
        focus = use = 0
        for head, full in groups[g]:
            f = bool(re.search(pat, head, re.I))
            focus += f
            use += f or len(re.findall(pat, full, re.I)) >= 3
        row += [focus, use, round(100 * use / len(groups[g]))]
    print(f"{name:<24}{row[0]:>12}{row[1]:>13}{row[2]:>5}{row[3]:>13}{row[4]:>14}{row[5]:>5}{row[2] - row[5]:>+15}")

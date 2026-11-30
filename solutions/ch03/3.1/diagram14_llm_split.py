"""Завдання 3.1-5. Згадки 14 видів діаграм окремо в працях про LLM і в інших.

  python solutions/ch03/3.1/diagram14_llm_split.py

Праця «про LLM» — шаблон LLM з corpus_stats.py у назві чи анотації; рівні «фокус» і «використання» —
як у tools/diagram14_stats.py.
"""
import json
import re
import sys
from pathlib import Path

ТУТ = Path(__file__).resolve().parent
sys.path.insert(0, str(ТУТ.parents[2] / "tools"))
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
print(f"Праць: {len(items)}; про LLM: {n1}; інших: {n0}")
print(f"{'Вид діаграми':<24}{'LLM, фокус':>12}{'LLM, викор.':>13}{'%':>5}{'інші, фокус':>13}{'інші, викор.':>14}{'%':>5}{'різниця, п.п.':>15}")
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

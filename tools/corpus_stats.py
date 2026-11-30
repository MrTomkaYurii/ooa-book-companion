"""Бібліометричний аналіз корпусу статей книги: види діаграм UML, нотації й частка LLM за роками.

Використання:  python tools/corpus_stats.py [--json out.json]

Джерела: articles/metadata.json (назва + анотація для всіх праць корпусу) і articles/_text/<код>.txt
(повні тексти, де є). Праця «згадує» вид діаграми, якщо відповідний шаблон трапляється в назві
чи анотації (рівень «фокус») або щонайменше 3 рази в повному тексті (рівень «використання»).
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Корпус статей не публікується разом з репозиторієм (авторські права на PDF): змінна OOA_ARTICLES,
# інакше articles/ у репозиторії або поруч із ним (структура робочого проєкту книги).
import os  # noqa: E402
ART = Path(os.environ.get("OOA_ARTICLES") or next((p for p in (ROOT / "articles", ROOT.parent / "articles")
                                                   if (p / "metadata.json").exists()), ROOT / "articles"))

DIAGRAMS = {
    "класів": r"class[- ]diagram|class model|domain model",
    "послідовності": r"sequence[- ]diagram",
    "прецедентів": r"use[- ]case[- ]diagram|use[- ]case model",
    "станів (автомати)": r"state[- ]machine|statechart|state diagram",
    "діяльності": r"activity[- ]diagram",
    "компонентів/розгортання": r"component[- ]diagram|deployment[- ]diagram",
    "обʼєктів": r"object[- ]diagram",
    "пакетів": r"package[- ]diagram",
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

    print(f"Праць у корпусі: {n}; з повним текстом: {with_text}")
    print("\n1. Види діаграм UML (кількість праць)")
    print(f"{'Вид діаграми':<26}{'у назві/анотації':>18}{'у праці загалом':>17}")
    for k in DIAGRAMS:
        print(f"{k:<26}{focus[k]:>18}{use[k]:>17}")
    print("\n2. Нотації й формати (кількість праць)")
    print(f"{'Нотація':<26}{'у назві/анотації':>18}{'у праці загалом':>17}")
    for k in NOTATIONS:
        print(f"{k:<26}{nfocus[k]:>18}{nuse[k]:>17}")
    print("\n3. Праці про LLM за роками (за назвою й анотацією)")
    print(f"{'Рік':<6}{'праць':>7}{'з LLM':>7}{'частка':>9}")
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

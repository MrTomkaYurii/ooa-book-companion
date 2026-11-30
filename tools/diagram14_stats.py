"""Згадки 14 видів діаграм UML 2.5.1 у корпусі статей книги (підрозділ 3.1).

  python tools/diagram14_stats.py [--json out.json]

Методика та сама, що в corpus_stats.py (підрозділ 2.2): «фокус» — термін у назві чи анотації;
«використання» — у назві чи анотації або щонайменше 3 рази в повному тексті.
"""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Корпус статей не публікується з репозиторієм: OOA_ARTICLES, інакше articles/ у репозиторії або поруч (як у corpus_stats.py)
ART = Path(os.environ.get("OOA_ARTICLES") or next((p for p in (ROOT / "articles", ROOT.parent / "articles")
                                                   if (p / "metadata.json").exists()), ROOT / "articles"))
KINDS = [  # (вид, група, шаблон)
    ("класів", "структури", r"class[- ]diagram|class model|domain model"),
    ("обʼєктів", "структури", r"object[- ]diagram"),
    ("пакетів", "структури", r"package[- ]diagram"),
    ("компонентів", "структури", r"component[- ]diagram"),
    ("композитної структури", "структури", r"composite[- ]structure"),
    ("розгортання", "структури", r"deployment[- ]diagram"),
    ("профілів", "структури", r"profile[- ]diagram|uml profile"),
    ("прецедентів", "поведінки", r"use[- ]case[- ]diagram|use[- ]case model"),
    ("діяльності", "поведінки", r"activity[- ]diagram"),
    ("станів", "поведінки", r"state[- ]machine|statechart|state diagram"),
    ("послідовності", "взаємодії", r"sequence[- ]diagram"),
    ("комунікації", "взаємодії", r"communication[- ]diagram|collaboration[- ]diagram"),
    ("огляду взаємодії", "взаємодії", r"interaction[- ]overview"),
    ("часова", "взаємодії", r"timing[- ]diagram"),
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
        res.append({"вид": name, "група": group, "фокус": focus, "використання": use})
    print(f"Праць у корпусі: {len(items)}")
    print(f"{'Вид діаграми':<24}{'група':<12}{'у назві/анотації':>18}{'у праці загалом':>17}")
    for r in res:
        print(f"{r['вид']:<24}{r['група']:<12}{r['фокус']:>18}{r['використання']:>17}")
    zero = [r["вид"] for r in res if r["використання"] == 0]
    print(f"Видів без жодної праці (рівень «використання»): {len(zero)}" + (f" — {', '.join(zero)}" if zero else ""))
    if "--json" in sys.argv:
        json.dump(res, open(sys.argv[sys.argv.index("--json") + 1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()

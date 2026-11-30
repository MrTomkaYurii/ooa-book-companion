"""Аудит артефактів моделювання в репозиторії за евристиками, близькими до Romeo et al. (ICSE 2025):
розширення файлу + перевірка вмісту (чи справді це UML), вид діаграми, співвідношення з кодом.

Використання:  python tools/uml_audit.py <тека> [<тека> ...] [--profile профіль.json]

Профіль моделювання (JSON) задає мінімальну кількість діаграм кожного виду, дозволені формати
і максимальну частку неформальних схем; інструмент звітує про відповідність профілю.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

CODE_EXT = {".py", ".java", ".kt", ".ts", ".cs", ".rs", ".js", ".go", ".cpp", ".c"}
SKIP = {".git", "node_modules", "papyrus", "rust", "kotlin_dl", "_preview", "__pycache__", "experiment"}

PUML_TYPES = [  # (вид, шаблон) — перевіряються по порядку: специфічні ключові слова раніше загальних стрілок
    ("mindmap (не UML)", r"^@startmindmap"),
    ("станів", r"^\s*state\s+\S|^\s*\[\*\]\s*-->"),
    ("компонентів/розгортання", r"^\s*(component|node|artifact|deployment)\s+\S"),
    ("діяльності", r"^\s*start\s*$|^\s*:[^;]+;\s*$|^\s*fork\s*$"),
    ("послідовності", r"^\s*(participant|actor|boundary|control|entity|database)\b.*$|^\s*\S+\s*-+>>?\s*\S+\s*:"),
    ("прецедентів", r"^\s*usecase\b|^\s*\([^)]+\)\s*(as|-)"),
    ("класів", r"^\s*(abstract\s+)?(class|interface|enum)\s+\S"),
    ("обʼєктів", r"^\s*object\s+\S"),
    ("інше (rectangle, package)", r"^\s*(rectangle|package)\s+"),
]
MERMAID = {"classDiagram": "класів", "sequenceDiagram": "послідовності", "stateDiagram": "станів",
           "flowchart": "діяльності", "graph": "діяльності"}


def puml_type(text):
    for name, pat in PUML_TYPES:
        if re.search(pat, text, flags=re.M):
            return name
    return "не розпізнано"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    profile = None
    if "--profile" in args:
        i = args.index("--profile")
        profile = json.load(open(args[i + 1], encoding="utf-8"))
        args = args[:i] + args[i + 2:]
    fmt, kinds, code = Counter(), Counter(), Counter()
    images = 0
    for root in args:
        for p in Path(root).rglob("*"):
            if not p.is_file() or any(part in SKIP for part in p.parts):
                continue
            ext = p.suffix.lower()
            if ext in CODE_EXT:
                code[ext] += 1
            elif ext in {".puml", ".plantuml"}:
                t = p.read_text(encoding="utf-8", errors="ignore")
                if "@start" in t:
                    fmt["PlantUML (.puml)"] += 1
                    kinds[puml_type(t)] += 1
            elif ext == ".mmd":
                t = p.read_text(encoding="utf-8", errors="ignore").lstrip()
                fmt["Mermaid (.mmd)"] += 1
                kinds[next((v for k, v in MERMAID.items() if t.startswith(k)), "не розпізнано")] += 1
            elif ext in {".uml", ".xmi"}:
                t = p.read_text(encoding="utf-8", errors="ignore")
                if re.search(r'xmlns:uml="[^"]*uml', t, flags=re.I):  # справжній UML, а не будь-який XML
                    fmt["UML XMI (.uml/.xmi)"] += 1
                    kinds["модель (XMI, без діаграм)"] += 1
            elif ext in {".png", ".svg"} and re.match(r"fig", p.name):
                images += 1
    total_code = sum(code.values())
    total_models = sum(fmt.values())
    print("1. Формати артефактів моделювання")
    for k, v in fmt.most_common():
        print(f"   {k:<26}{v:>5}")
    print(f"   {'усього':<26}{total_models:>5}")
    print("2. Види діаграм (за вмістом)")
    for k, v in kinds.most_common():
        print(f"   {k:<26}{v:>5}")
    print("3. Код")
    for k, v in code.most_common():
        print(f"   {k:<26}{v:>5}")
    print(f"   {'усього файлів коду':<26}{total_code:>5}")
    print(f"4. Зображення рисунків (fig*.png/.svg): {images}")
    if total_code:
        print(f"5. Артефактів моделювання на 100 файлів коду: {total_models / total_code * 100:.1f}")
    if profile:
        print(f"6. Відповідність профілю «{profile['проєкт']}»")
        bad = 0
        for r in profile["вимоги"]:
            n = kinds.get(r["вид"], 0)
            ok = n >= r["мінімум"]
            bad += not ok
            print(f"   [{'так' if ok else 'НІ '}] {r['вид']}: {n} (потрібно ≥ {r['мінімум']}) — {r['мета']}")
        extra = [k for k in fmt if k not in profile["формати_дозволені"]]
        bad += bool(extra)
        print(f"   [{'так' if not extra else 'НІ '}] формати лише дозволені{': ' + ', '.join(extra) if extra else ''}")
        informal = kinds.get("інше (rectangle, package)", 0) + kinds.get("не розпізнано", 0)
        share = informal / max(sum(kinds.values()), 1)
        ok = share <= profile["максимум_неформальних_частка"]
        bad += not ok
        print(f"   [{'так' if ok else 'НІ '}] частка неформальних схем {share:.0%} (допустимо ≤ "
              f"{profile['максимум_неформальних_частка']:.0%})")
        print(f"   Невідповідностей: {bad}")


if __name__ == "__main__":
    main()

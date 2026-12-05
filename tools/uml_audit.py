"""Audit of modelling artefacts in a repository by heuristics close to Romeo et al. (ICSE 2025):
file extension + content check (is it really UML), diagram kind, ratio to code.

Usage:  python tools/uml_audit.py <folder> [<folder> ...] [--profile profile.json]

A modelling profile (JSON) sets the minimum number of diagrams of every kind, the allowed formats
and the maximum share of informal drawings; the tool reports the conformance to the profile.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

CODE_EXT = {".py", ".java", ".kt", ".ts", ".cs", ".rs", ".js", ".go", ".cpp", ".c"}
SKIP = {".git", "node_modules", "papyrus", "rust", "kotlin_dl", "_preview", "__pycache__", "experiment"}

PUML_TYPES = [  # (kind, pattern) — checked in order: specific keywords before general arrows
    ("mindmap (not UML)", r"^@startmindmap"),
    ("state", r"^\s*state\s+\S|^\s*\[\*\]\s*-->"),
    ("component/deployment", r"^\s*(component|node|artifact|deployment)\s+\S"),
    ("activity", r"^\s*start\s*$|^\s*:[^;]+;\s*$|^\s*fork\s*$"),
    ("sequence", r"^\s*(participant|actor|boundary|control|entity|database)\b.*$|^\s*\S+\s*-+>>?\s*\S+\s*:"),
    ("use case", r"^\s*usecase\b|^\s*\([^)]+\)\s*(as|-)"),
    ("class", r"^\s*(abstract\s+)?(class|interface|enum)\s+\S"),
    ("object", r"^\s*object\s+\S"),
    ("other (rectangle, package)", r"^\s*(rectangle|package)\s+"),
]
MERMAID = {"classDiagram": "class", "sequenceDiagram": "sequence", "stateDiagram": "state",
           "flowchart": "activity", "graph": "activity"}


def puml_type(text):
    for name, pat in PUML_TYPES:
        if re.search(pat, text, flags=re.M):
            return name
    return "not recognised"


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
                kinds[next((v for k, v in MERMAID.items() if t.startswith(k)), "not recognised")] += 1
            elif ext in {".uml", ".xmi"}:
                t = p.read_text(encoding="utf-8", errors="ignore")
                if re.search(r'xmlns:uml="[^"]*uml', t, flags=re.I):  # real UML, not just any XML
                    fmt["UML XMI (.uml/.xmi)"] += 1
                    kinds["model (XMI, no diagrams)"] += 1
            elif ext in {".png", ".svg"} and re.match(r"fig", p.name):
                images += 1
    total_code = sum(code.values())
    total_models = sum(fmt.values())
    print("1. Formats of modelling artefacts")
    for k, v in fmt.most_common():
        print(f"   {k:<26}{v:>5}")
    print(f"   {'total':<26}{total_models:>5}")
    print("2. Diagram kinds (by content)")
    for k, v in kinds.most_common():
        print(f"   {k:<26}{v:>5}")
    print("3. Code")
    for k, v in code.most_common():
        print(f"   {k:<26}{v:>5}")
    print(f"   {'total code files':<26}{total_code:>5}")
    print(f"4. Figure images (fig*.png/.svg): {images}")
    if total_code:
        print(f"5. Modelling artefacts per 100 code files: {total_models / total_code * 100:.1f}")
    if profile:
        print(f"6. Conformance to the profile \"{profile['project']}\"")
        bad = 0
        for r in profile["requirements"]:
            n = kinds.get(r["kind"], 0)
            ok = n >= r["minimum"]
            bad += not ok
            print(f"   [{'yes' if ok else 'NO '}] {r['kind']}: {n} (required ≥ {r['minimum']}) — {r['goal']}")
        extra = [k for k in fmt if k not in profile["formats_allowed"]]
        bad += bool(extra)
        print(f"   [{'yes' if not extra else 'NO '}] only allowed formats{': ' + ', '.join(extra) if extra else ''}")
        informal = kinds.get("other (rectangle, package)", 0) + kinds.get("not recognised", 0)
        share = informal / max(sum(kinds.values()), 1)
        ok = share <= profile["max_informal_share"]
        bad += not ok
        print(f"   [{'yes' if ok else 'NO '}] share of informal drawings {share:.0%} (allowed ≤ "
              f"{profile['max_informal_share']:.0%})")
        print(f"   Nonconformities: {bad}")


if __name__ == "__main__":
    main()

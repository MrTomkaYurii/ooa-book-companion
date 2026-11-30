"""Завдання 5.2-6. check_domain_model.py + перевірка Н100: ієрархії, підкласи яких не мають власних ознак.

  python solutions/ch05/5.2/check_hierarchy.py <модель.puml> [...]

Для кожного узагальнення (надклас <|-- підклас) підклас перевіряється: чи є власні атрибути або асоціації.
  «порожній»        — ні атрибутів, ні асоціацій;
  «порожня ієрархія» — порожні ВСІ підкласи надкласу: ймовірно, перелічення, змодельоване спадкуванням.
Це попередження для рецензента: підклас законно може відрізнятися лише обмеженнями чи станом.
"""
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from check_domain_model import check, parse  # noqa: E402

GEN = re.compile(r'^\s*"?([^\s"\']+)"?\s+(<\|[-.]+[a-z]*[-.]*|[-.]+[a-z]*[-.]*\|>)\s+"?([^\s":]+)"?')


def hierarchy(path):
    classes, _kinds, members, assocs = parse(path)
    text = Path(path).read_text(encoding="utf-8")
    children = defaultdict(list)
    constrained = set(re.findall(r"^\s*(?:note\s+\w+\s+of\s+)(\S+)", text, re.M))
    for line in text.splitlines():
        m = GEN.match(line)
        if m:
            a, arrow, b = m.groups()
            parent, child = (a, b) if arrow.startswith("<|") else (b, a)
            children[parent].append(child)
    findings = []
    for parent, kids in children.items():
        empty = [k for k in kids if not members.get(k) and k not in children
                 and not any(k in (a[0], a[4]) for a in assocs)]
        if empty and len(empty) == len(kids):
            findings.append(f"[Н100] порожня ієрархія «{parent}» ← {', '.join(kids)}: ймовірно, перелічення")
        else:
            findings += [f"[Н100] підклас «{k}» надкласу «{parent}» без власних атрибутів і асоціацій" for k in empty]
    return sum(map(len, children.values())), findings


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for path in sys.argv[1:]:
        classes, assocs, problems = check(path)
        generalizations, findings = hierarchy(path)
        print(f"{Path(path).name}: А1–А5 — {len(problems)}; узагальнень {generalizations}; Н100 — {len(findings)}")
        for f in findings:
            print("   " + f)

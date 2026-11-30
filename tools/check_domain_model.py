"""Автоматизована перевірка моделі предметної області, записаної в PlantUML.

Реалізує перевірки (А1)–(А5) контрольного переліку з підрозділу 5.2.6:
  А1 — немає операцій, позначок видимості та навігованих асоціацій;
  А2 — атрибути не посилаються на класи моделі й не є зовнішніми ключами (…Id);
  А3 — типи атрибутів є примітивами UML або оголошеними DataType/Enumeration;
  А4 — кратність кінця з боку композита не перевищує 1;
  А5 — кожна асоціація має назву та кратності на обох кінцях.

Використання:  python check_domain_model.py <model.puml>
Код повернення: 0 — порушень немає, 1 — є порушення.
"""
import re
import sys

PRIMITIVES = {"Integer", "String", "Boolean", "Real", "UnlimitedNatural"}
CLASS_RE = re.compile(r'^\s*(class|enum|abstract class)\s+"?([^\s"{<]+)"?\s*(<<\s*(\w+)\s*>>)?\s*(\{)?')
ASSOC_RE = re.compile(
    r'^\s*"?([^\s"]+)"?\s+(?:"([^"]+)"\s+)?([*o<]?(?:-+|\.+)[*o>]?)\s+(?:"([^"]+)"\s+)?"?([^\s":]+)"?\s*(?::\s*(.+))?$')
VISIBILITY = ("+", "-", "#", "~")


def parse(path):
    classes, kinds, members = [], {}, {}
    assocs, current = [], None
    for raw in open(path, encoding="utf-8"):
        line = raw.split("'")[0].rstrip() if not raw.lstrip().startswith("'") else ""
        if not line.strip():
            continue
        if current:
            if line.strip() == "}":
                current = None
            else:
                members[current].append(line.strip())
            continue
        m = CLASS_RE.match(line)
        if m:
            name = m.group(2)
            kind = "enum" if m.group(1) == "enum" else (m.group(4) or "class")
            classes.append(name)
            kinds[name] = kind
            members[name] = []
            if m.group(5):
                current = name
            continue
        if "[hidden]" in line or line.lstrip().startswith(("note", "skinparam", "hide", "@", "!", "package", "}")):
            continue
        a = ASSOC_RE.match(line)
        if a and a.group(1) in kinds and a.group(5) in kinds:
            assocs.append(a.groups())
    return classes, kinds, members, assocs


def upper_bound(mult):
    if mult is None:
        return None
    up = mult.split("..")[-1].strip()
    return float("inf") if up == "*" else int(up)


def check(path):
    classes, kinds, members, assocs = parse(path)
    datatypes = {c for c, k in kinds.items() if k in ("dataType", "enum", "enumeration")}
    model_classes = {c for c, k in kinds.items() if c not in datatypes}
    problems = []
    for c in classes:
        if kinds[c] == "enum":
            continue
        for mbr in members[c]:
            if "(" in mbr:
                problems.append(("А1", f"{c}: операція «{mbr}» на рівні аналізу"))
                continue
            if mbr.startswith(VISIBILITY):
                problems.append(("А1", f"{c}: позначка видимості в «{mbr}»"))
            mbr_clean = mbr.lstrip("+-#~ ")
            if ":" not in mbr_clean:
                problems.append(("А3", f"{c}: атрибут «{mbr_clean}» без типу"))
                continue
            name, typ = [s.strip() for s in mbr_clean.split(":", 1)]
            typ = re.sub(r"\[.*\]|\{.*\}", "", typ).strip()  # прибрати кратність і модифікатори
            if re.search(r"Id$|ID$", name):
                problems.append(("А2", f"{c}.{name}: зовнішній ключ замість асоціації"))
            if typ in model_classes:
                problems.append(("А2", f"{c}.{name}: тип «{typ}» — клас моделі (дублює асоціацію)"))
            elif typ not in PRIMITIVES and typ not in datatypes:
                problems.append(("А3", f"{c}.{name}: тип «{typ}» не оголошено в моделі"))
    for left, lmult, arrow, rmult, right, label in assocs:
        if arrow.endswith("|>") or arrow.startswith("<|"):
            continue
        if arrow.startswith(".") or "." in arrow:
            problems.append(("А1", f"{left} {arrow} {right}: залежність — елемент проєктної моделі"))
            continue
        if arrow.endswith(">") or arrow.startswith("<"):
            problems.append(("А1", f"{left} {arrow} {right}: навігована асоціація"))
        if arrow.startswith("*") and (upper_bound(lmult) or 1) > 1:
            problems.append(("А4", f"{left} *-- {right}: кратність композита «{lmult}» > 1"))
        if arrow.endswith("*") and (upper_bound(rmult) or 1) > 1:
            problems.append(("А4", f"{left} --* {right}: кратність композита «{rmult}» > 1"))
        if not label:
            problems.append(("А5", f"{left} — {right}: асоціація без назви"))
        if not lmult or not rmult:
            problems.append(("А5", f"{left} — {right}: не вказано кратність на одному з кінців"))
    return classes, assocs, problems


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    path = sys.argv[1]
    classes, assocs, problems = check(path)
    print(f"Модель: {path}")
    print(f"Класифікаторів: {len(classes)}; асоціацій і зв'язків: {len(assocs)}")
    if not problems:
        print("Порушень перевірок А1–А5 не виявлено.")
        sys.exit(0)
    print(f"Виявлено порушень: {len(problems)}")
    for code, msg in sorted(problems):
        print(f"  [{code}] {msg}")
    sys.exit(1)

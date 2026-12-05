"""Automated check of a domain model written in PlantUML.

Implements checks (A1)–(A5) of the checklist in section 5.2.6:
  A1 — no operations, visibility marks or navigable associations;
  A2 — attributes do not refer to model classes and are not foreign keys (…Id);
  A3 — attribute types are UML primitives or declared DataType/Enumeration;
  A4 — the multiplicity of the composite end does not exceed 1;
  A5 — every association has a name and multiplicities at both ends.

Usage:  python check_domain_model.py <model.puml>
Exit code: 0 — no violations, 1 — violations found.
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
                problems.append(("A1", f"{c}: operation '{mbr}' at the analysis level"))
                continue
            if mbr.startswith(VISIBILITY):
                problems.append(("A1", f"{c}: visibility mark in '{mbr}'"))
            mbr_clean = mbr.lstrip("+-#~ ")
            if ":" not in mbr_clean:
                problems.append(("A3", f"{c}: attribute '{mbr_clean}' has no type"))
                continue
            name, typ = [s.strip() for s in mbr_clean.split(":", 1)]
            typ = re.sub(r"\[.*\]|\{.*\}", "", typ).strip()  # strip multiplicity and modifiers
            if re.search(r"Id$|ID$", name):
                problems.append(("A2", f"{c}.{name}: foreign key instead of an association"))
            if typ in model_classes:
                problems.append(("A2", f"{c}.{name}: type '{typ}' is a model class (duplicates an association)"))
            elif typ not in PRIMITIVES and typ not in datatypes:
                problems.append(("A3", f"{c}.{name}: type '{typ}' is not declared in the model"))
    for left, lmult, arrow, rmult, right, label in assocs:
        if arrow.endswith("|>") or arrow.startswith("<|"):
            continue
        if arrow.startswith(".") or "." in arrow:
            problems.append(("A1", f"{left} {arrow} {right}: a dependency is a design model element"))
            continue
        if arrow.endswith(">") or arrow.startswith("<"):
            problems.append(("A1", f"{left} {arrow} {right}: navigable association"))
        if arrow.startswith("*") and (upper_bound(lmult) or 1) > 1:
            problems.append(("A4", f"{left} *-- {right}: composite multiplicity '{lmult}' > 1"))
        if arrow.endswith("*") and (upper_bound(rmult) or 1) > 1:
            problems.append(("A4", f"{left} --* {right}: composite multiplicity '{rmult}' > 1"))
        if not label:
            problems.append(("A5", f"{left} — {right}: association without a name"))
        if not lmult or not rmult:
            problems.append(("A5", f"{left} — {right}: multiplicity missing at one end"))
    return classes, assocs, problems


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    path = sys.argv[1]
    classes, assocs, problems = check(path)
    print(f"Model: {path}")
    print(f"Classifiers: {len(classes)}; associations and links: {len(assocs)}")
    if not problems:
        print("No violations of checks A1–A5 found.")
        sys.exit(0)
    print(f"Violations found: {len(problems)}")
    for code, msg in sorted(problems):
        print(f"  [{code}] {msg}")
    sys.exit(1)

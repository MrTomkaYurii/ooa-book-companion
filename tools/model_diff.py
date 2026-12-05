"""Semantic comparison of two versions of a PlantUML domain model.

Unlike a line-based `git diff`, it compares model elements: classifiers, attributes (with types and
multiplicities), enumeration literals and associations (with multiplicities), and classifies every change
by its impact on data and code:
  COMPATIBLE — existing data and clients need no changes;
  MIGRATION  — data migration or code changes are required;
  BREAKING   — removal or narrowing: breaks existing data or clients.

Usage:  python tools/model_diff.py <old.puml> <new.puml>
Exit code: 0 — no breaking changes, 1 — there are breaking changes.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from check_domain_model import parse  # noqa: E402

ATTR_RE = re.compile(r"^(/?)([^\s:]+)\s*:\s*([^\s\[]+)\s*(\[[^\]]+\])?")


def bounds(mult):
    """'0..1' -> (0, 1); '*' -> (0, inf); None -> (1, 1)."""
    if not mult:
        return 1, 1
    mult = mult.strip("[] ")
    parts = mult.split("..")
    lo = 0 if parts[0] == "*" else int(parts[0])
    up = parts[-1]
    return lo, float("inf") if up == "*" else int(up)


def model(path):
    classes, kinds, members, assocs = parse(path)
    attrs, literals = {}, {}
    for c in classes:
        if kinds[c] == "enum":
            literals[c] = set(members[c])
            continue
        for m in members[c]:
            a = ATTR_RE.match(m)
            if a:
                attrs[(c, a.group(1) + a.group(2))] = (a.group(3), a.group(4) or "")
    links = {}
    for left, m1, _arrow, m2, right, name in assocs:
        links[(left, right, (name or "").strip(" <>"))] = (m1, m2)
    return kinds, attrs, literals, links


def widening(old, new):
    (lo1, up1), (lo2, up2) = bounds(old), bounds(new)
    if (lo1, up1) == (lo2, up2):
        return None
    return lo2 <= lo1 and up2 >= up1


def diff(old_path, new_path):
    k1, a1, l1, s1 = model(old_path)
    k2, a2, l2, s2 = model(new_path)
    changes = []
    for c in sorted(k2.keys() - k1.keys()):
        changes.append(("COMPATIBLE", f"added classifier {c} ({k2[c]})"))
    for c in sorted(k1.keys() - k2.keys()):
        changes.append(("BREAKING", f"removed classifier {c}"))
    for key in sorted(a2.keys() - a1.keys()):
        if key[0] not in k1:
            continue  # attributes of a new classifier are already counted
        typ, mult = a2[key]
        optional = bounds(mult)[0] == 0 or key[1].startswith("/")
        changes.append(("COMPATIBLE" if optional else "MIGRATION",
                        f"{key[0]}: added attribute {key[1]} : {typ}{' ' + mult if mult else ''}"
                        + ("" if optional else " (required)")))
    for key in sorted(a1.keys() - a2.keys()):
        if key[0] in k2:
            changes.append(("BREAKING", f"{key[0]}: removed attribute {key[1]}"))
    for key in sorted(a1.keys() & a2.keys()):
        (t1, m1), (t2, m2) = a1[key], a2[key]
        if t1 != t2:
            changes.append(("MIGRATION", f"{key[0]}.{key[1]}: type {t1} → {t2}"))
        w = widening(m1, m2)
        if w is not None:
            changes.append(("COMPATIBLE" if w else "BREAKING",
                            f"{key[0]}.{key[1]}: multiplicity {m1 or '[1]'} → {m2 or '[1]'}"))
    for c in sorted(l1.keys() & l2.keys()):
        for lit in sorted(l2[c] - l1[c]):
            changes.append(("COMPATIBLE", f"{c}: added literal {lit} (check exhaustive branching in code)"))
        for lit in sorted(l1[c] - l2[c]):
            changes.append(("BREAKING", f"{c}: removed literal {lit}"))
    for key in sorted(s2.keys() - s1.keys()):
        m1, m2 = s2[key]
        optional = bounds(m1)[0] == 0 and bounds(m2)[0] == 0
        changes.append(("COMPATIBLE" if optional else "MIGRATION",
                        f"added association {key[0]} \"{m1}\" — \"{m2}\" {key[1]} : {key[2]}"))
    for key in sorted(s1.keys() - s2.keys()):
        changes.append(("BREAKING", f"removed association {key[0]} — {key[1]} : {key[2]}"))
    for key in sorted(s1.keys() & s2.keys()):
        for end, old, new in ((key[0], s1[key][0], s2[key][0]), (key[1], s1[key][1], s2[key][1])):
            w = widening(old, new)
            if w is not None:
                changes.append(("COMPATIBLE" if w else "BREAKING",
                                f"association '{key[2]}': multiplicity at {end} {old} → {new}"))
    return changes


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    old, new = sys.argv[1], sys.argv[2]
    changes = diff(old, new)
    print(f"Model comparison: {Path(old).name} → {Path(new).name}")
    if not changes:
        print("No model changes (only formatting or comments differ).")
    for level, text in changes:
        print(f"  [{level:<9}] {text}")
    counts = {lvl: sum(1 for x, _ in changes if x == lvl) for lvl in ("COMPATIBLE", "MIGRATION", "BREAKING")}
    print("Summary: " + "; ".join(f"{k.lower()} — {v}" for k, v in counts.items()))
    return 1 if counts["BREAKING"] else 0


if __name__ == "__main__":
    sys.exit(main())

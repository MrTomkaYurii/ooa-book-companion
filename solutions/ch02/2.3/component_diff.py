"""Exercise 2.3-3. Semantic comparison of PlantUML component diagrams: provided and required interfaces, dependencies.

  python solutions/ch02/2.3/component_diff.py <old.puml> <new.puml>

Recognises the notation of contexts.puml (Fig. 2.15):
  component "Name" as K       interface "Name" as I
  K -up- I                     — K PROVIDES I (a line without an arrow between a component and an interface)
  K ..> I : <<use>>            — K REQUIRES I
  K ..> M : <<subscription>> Event — K depends on an event published by M
Classification (from the point of view of existing clients and deployment):
  COMPATIBLE — a new provided interface; a dropped requirement; a new component; a new subscription to an existing publisher;
  MIGRATION  — a new requirement of an interface someone provides (deployment order changes, contract tests needed);
  BREAKING   — an interface someone requires is no longer provided; a new requirement without a provider;
               a component others depend on is removed; an interface is moved to another component.
"""
import re
import sys
from pathlib import Path

DECL = re.compile(r'^\s*(component|interface|queue)\s+"([^"]+)"\s+as\s+(\w+)')
PROV = re.compile(r"^\s*(\w+)\s+-(?:up|down|left|right)?-\s+(\w+)\s*$")
USE = re.compile(r"^\s*(\w+)\s+\.\.>\s+(\w+)\s*:\s*<<\s*use\s*>>")
SUB = re.compile(r"^\s*(\w+)\s+\.\.>\s+(\w+)\s*:\s*<<\s*subscription\s*>>\s*(\S+)")


def parse(path):
    names, kinds = {}, {}
    provides, requires, subs = set(), set(), set()
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if (m := DECL.match(line)):
            kinds[m.group(3)], names[m.group(3)] = m.group(1), m.group(2)
    n = lambda a: names.get(a, a)  # noqa: E731
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if (m := PROV.match(line)) and {kinds.get(m.group(1)), kinds.get(m.group(2))} == {"component", "interface"}:
            c, i = (m.group(1), m.group(2)) if kinds[m.group(1)] == "component" else (m.group(2), m.group(1))
            provides.add((n(c), n(i)))
        elif (m := USE.match(line)) and kinds.get(m.group(2)) == "interface":
            requires.add((n(m.group(1)), n(m.group(2))))
        elif (m := SUB.match(line)):
            subs.add((n(m.group(1)), n(m.group(2)), m.group(3)))
    comps = {names[a] for a, k in kinds.items() if k == "component"}
    return comps, provides, requires, subs


def diff(old, new):
    c1, p1, r1, s1 = parse(old)
    c2, p2, r2, s2 = parse(new)
    out = []
    provider2 = {i: c for c, i in p2}
    for c in sorted(c2 - c1):
        out.append(("COMPATIBLE", f"added component {c}"))
    for c in sorted(c1 - c2):
        dependants = sorted({x for x, i in r1 if (c, i) in p1} | {x for x, m, _ in s1 if m == c})
        out.append(("BREAKING" if dependants else "COMPATIBLE",
                    f"removed component {c}" + (f"; depended on by: {', '.join(dependants)}" if dependants else "")))
    for c, i in sorted(p2 - p1):
        previous = next((x for x, j in p1 if j == i), None)
        if previous and previous != c:
            out.append(("BREAKING", f"interface {i} moved: {previous} → {c} (clients must change address/dependency)"))
        else:
            out.append(("COMPATIBLE", f"{c} provides a new interface {i}"))
    for c, i in sorted(p1 - p2):
        if any(j == i for _, j in p2):
            continue                                                     # already counted as a move
        clients = sorted(x for x, j in r2 if j == i)
        out.append(("BREAKING" if clients else "COMPATIBLE",
                    f"{c} no longer provides {i}" + (f"; required by: {', '.join(clients)}" if clients else "")))
    for c, i in sorted(r2 - r1):
        if i in provider2:
            out.append(("MIGRATION", f"{c} now requires {i} (provided by {provider2[i]}): deployment order, "
                                    f"contract tests"))
        else:
            out.append(("BREAKING", f"{c} requires {i}, but no component provides it"))
    for c, i in sorted(r1 - r2):
        out.append(("COMPATIBLE", f"{c} no longer requires {i}"))
    for c, m, e in sorted(s2 - s1):
        out.append(("COMPATIBLE" if m in c2 else "BREAKING", f"{c} subscribed to event {e} of {m}"))
    for c, m, e in sorted(s1 - s2):
        out.append(("COMPATIBLE", f"{c} unsubscribed from event {e} of {m}"))
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    old, new = sys.argv[1], sys.argv[2]
    changes = diff(old, new)
    print(f"Component diagram comparison: {Path(old).name} → {Path(new).name}")
    for lvl, text in changes:
        print(f"  [{lvl:<9}] {text}")
    counts = {lvl: sum(1 for x, _ in changes if x == lvl) for lvl in ("COMPATIBLE", "MIGRATION", "BREAKING")}
    print("Summary: " + "; ".join(f"{k.lower()} — {v}" for k, v in counts.items()))
    return 1 if counts["BREAKING"] else 0


if __name__ == "__main__":
    sys.exit(main())

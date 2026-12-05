"""Exercise 2.3-6. Check the link "architecture decision record (ADR) ↔ model elements" in both directions.

  python solutions/ch02/2.3/adr_check.py <project folder>        (ADRs in <folder>/adr/*.md, models in <folder>/models)

ADR → model: the "Elements:" line of a record lists elements separated by commas; each must exist:
  Class                        — a classifier of any class model in models/;
  Class.attribute              — an attribute (or enumeration literal) of that classifier;
  state --event--> state       — a transition of any state machine in models/;
  state                        — a state of any state machine;
  models/file.puml             — a model file.
Model → ADR: a PlantUML comment "' ADR-NNNN…" in a model file must point to an existing record adr/NNNN-*.md,
and that record must mention the model file in "Elements:".
Mandatory sections of a record (M. Nygard's template): Status, Context, Decision, Consequences.
Exit code 1 — there are violations (usable in a CI pipeline).
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from model_ci import puml_transitions  # noqa: E402
from model_diff import model  # noqa: E402

TRANS = re.compile(r"^(\S+)\s+--(\S+)-->\s+(\S+)$")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    root = Path(sys.argv[1])
    classes, members, transitions, states = set(), set(), set(), set()
    for f in sorted((root / "models").glob("*.puml")):
        t = f.read_text(encoding="utf-8")
        if re.search(r"^\s*(\[\*\]|\S+)\s+-+>\s+\S+\s*:", t, re.M) and "[*]" in t:
            tr = puml_transitions(f)
            transitions |= tr
            states |= {s for s, _, _ in tr} | {d for _, _, d in tr}
        else:
            kinds, attrs, literals, _ = model(f)
            classes |= set(kinds)
            members |= {f"{c}.{a.lstrip('/')}" for c, a in attrs} | {f"{c}.{l}" for c, ls in literals.items() for l in ls}
    violations = 0
    records = {}
    for adr in sorted((root / "adr").glob("[0-9][0-9][0-9][0-9]-*.md")):
        t = adr.read_text(encoding="utf-8")
        nnnn = adr.name[:4]
        m = re.search(r"^Elements:\s*(.+)$", t, re.M)
        refs = [x.strip() for x in m.group(1).split(",")] if m else []
        records[nnnn] = refs
        print(f"ADR-{nnnn} ({adr.name})")
        for section in ("Status:", "## Context", "## Decision", "## Consequences"):
            if section not in t:
                violations += 1
                print(f"  [VIOLATION] missing section '{section.strip('#: ')}'")
        if not refs:
            violations += 1
            print("  [VIOLATION] no 'Elements:' line — the decision is not tied to the model")
        for r in refs:
            if r.startswith("models/"):
                ok, what = (root / r).exists(), "model file"
            elif (tm := TRANS.match(r)):
                ok, what = (tm.group(1), tm.group(2), tm.group(3)) in transitions, "state machine transition"
            elif "." in r:
                ok, what = r in members, "attribute/literal"
            else:
                ok, what = r in classes or r in states, "classifier/state"
            violations += not ok
            print(f"  [{'OK' if ok else 'MISSING'}] {what}: {r}")
    for f in sorted((root / "models").glob("*.puml")):
        for nnnn in re.findall(r"^\s*'\s*ADR-(\d{4})", f.read_text(encoding="utf-8"), re.M):
            rel = f"models/{f.name}"
            if nnnn not in records:
                violations += 1
                print(f"[VIOLATION] {rel} refers to ADR-{nnnn}, which is not in adr/")
            elif rel not in records[nnnn]:
                violations += 1
                print(f"[VIOLATION] {rel} refers to ADR-{nnnn}, but the record does not list this file in 'Elements:'")
            else:
                print(f"[OK] {rel} → ADR-{nnnn} and back")
    print(f"Violations: {violations}")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())

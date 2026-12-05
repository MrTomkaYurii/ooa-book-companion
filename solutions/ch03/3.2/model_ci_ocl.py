"""Exercise 3.2-6. A model-checking pipeline step: the OCL document matches the model.

  python solutions/ch03/3.2/model_ci_ocl.py [<domain model.puml>]
  python solutions/ch03/3.2/model_ci_ocl.py --mutations     — which model changes the step blocks

Step 6a: an Ecore model is built from .puml and the whole delivery_v2.ocl is parsed against it.
Step 6b: the invariants are evaluated on a set of examples with expected results.
Exit code 1 means the merge is blocked. The step is called in the pipeline after tools/model_ci.py.
"""
import re
import sys
import tempfile
from pathlib import Path

from oclkit import DOMAIN, HERE, ocl, order

sys.stdout.reconfigure(encoding="utf-8")
DOC = HERE / "delivery_v2.ocl"
EXAMPLES = [  # (order, items, {invariant: expected result})
    ("good", [(2, 150, "pizza"), (1, 89, "juice")], {"I1": True, "I2": True, "I3": True, "I4": True, "B6": True}),
    ("empty", [], {"I1": False, "B6": False}),
    ("zero", [(0, 150, "pizza"), (2, 100, "juice")], {"I2": False, "B6": True}),
    ("too low", [(1, 120, "pizza")], {"B6": False}),
    ("boundary", [(2, 100, "pizza")], {"B6": True}),
    ("duplicate", [(1, 150, "pizza"), (1, 150, "pizza")], {"I4": False}),
    ("negative", [(1, -5, "pizza"), (3, 100, "juice")], {"I3": False}),
]


def invariants():
    block = re.search(r"context Order\n(.*?)\ncontext ", DOC.read_text(encoding="utf-8"), re.S).group(1)
    return {m.group(1): " ".join(m.group(3).split())
            for m in re.finditer(r"inv (\w+?)_(\w+):(.*?)(?=\ninv |\Z)", block, re.S)}


def step(puml):
    problems = []
    doc = ocl([("DOC", DOC)], puml)
    for line in doc:
        x = line.split("\t")
        if line.startswith("MODEL"):
            problems.append(line)
        if x[0] == "DOC" and x[1] != "ok":
            problems.append("6a parsing the document: " + x[3])
    if problems:
        return problems
    inv = invariants()
    script = [("INV", k, "Order", v) for k, v in inv.items()]
    for name, positions, expected in EXAMPLES:
        script += order(name, positions) + [("CHECK", k, name) for k in expected]
    out = [line.split("\t") for line in ocl(script, puml)]
    for x in out:
        if x[0] in ("PARSE", "ERROR") and x[2] == "fail":
            problems.append(f"6b {x[1]}: {x[3]}")
    for name, _p, expected in EXAMPLES:
        for k, value in expected.items():
            got = next((x[3] for x in out if x[:3] == ["CHECK", k, name]), "no result")
            if got != str(value).lower():
                problems.append(f"6b example «{name}», {k}: {got}, expected {str(value).lower()}")
    return problems


MUTATIONS = [  # (description, fragment of domain_v2.puml, replacement)
    ("no change", "", ""),
    ("attribute qty renamed → count", "  qty : Integer", "  count : Integer"),
    ("attribute Merchant.minOrder removed", "  minOrder : Money\n", ""),
    ("type of qty: Integer → String", "  qty : Integer", "  qty : String"),
    ("literal created removed", "<<enumeration>> {\n  created\n", "<<enumeration>> {\n"),
    ("class Merchant renamed → Supplier", "Merchant", "Supplier"),
    ("association «applies» removed (item—product)", 'OrderItem "0..*" -- "1" Product : applies >\n', ""),
    ("multiplicity of items 1..* → 0..*", '*-- "1..*" OrderItem', '*-- "0..*" OrderItem'),
    ("multiplicity of merchant 1 → 0..1", '"0..*" -- "1" Merchant', '"0..*" -- "0..1" Merchant'),
    ("association «places» renamed", " : places >", " : creates >"),
    ("attribute Order.comment added", "  number : String\n", "  number : String\n  comment : String [0..1]\n"),
]


def mutations():
    base = DOMAIN.read_text(encoding="utf-8")
    print(f"{'Model change':<52}{'OCL step':<10}first reason")
    for label, old, new in MUTATIONS:
        assert old in base, label
        f = Path(tempfile.mkdtemp()) / "domain.puml"
        f.write_text(base.replace(old, new) if old else base, encoding="utf-8")
        problems = step(f)
        print(f"{label:<52}{'BLOCKS' if problems else 'passes':<10}{problems[0][:95] if problems else ''}")


if __name__ == "__main__":
    if "--mutations" in sys.argv:
        mutations()
        sys.exit(0)
    model = Path(sys.argv[1]) if len(sys.argv) > 1 else DOMAIN
    problems = step(model)
    print(f"[{'ERROR' if problems else 'OK '}] 6. OCL: {DOC.name} ↔ {model.name}; examples {len(EXAMPLES)}")
    for p in problems:
        print("      " + p)
    sys.exit(1 if problems else 0)

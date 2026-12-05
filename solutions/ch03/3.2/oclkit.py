"""Shared part of exercises 3.2: PlantUML → Ecore model description for OclTool.java, and running OCL scripts.

Role names: the association ends in the domain model are unnamed, so by the OCL rule a role is the class name
with a lower-case first letter. The document delivery.ocl uses "items", so such names are set in roles.json.
Data types: the mapping (for example, Money → Real) is set there too.
"""
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE.parents[1] / "common"))
from javarun import run  # noqa: E402
from model_diff import bounds  # noqa: E402
from puml_convert import elements  # noqa: E402

DOMAIN = ROOT / "chapters/ch02/code/p23/models/domain_v2.puml"


def num(x):
    return -1 if x == float("inf") else x


def spec(puml, config=HERE / "roles.json"):
    cfg = json.loads(Path(config).read_text(encoding="utf-8"))
    mapped = cfg.get("types", {})
    els = elements(puml)
    rows = [("C", e[1], "enum" if e[2] == "enum" else "class") for e in els if e[0] == "C" and e[1] not in mapped]
    rows += [("L", e[1], e[2]) for e in els if e[0] == "L"]
    rows += [("A", e[1], e[2], mapped.get(e[3], e[3]), e[4], e[5], e[6])
             for e in els if e[0] == "A" and e[1] not in mapped]
    rows += [("A", c, a, t, 1, 1, 0) for c, a, t in cfg.get("extra_attributes", [])]
    roles = cfg.get("roles", {})
    lower_first = lambda s: s[:1].lower() + s[1:]
    for e in els:
        if e[0] != "S":
            continue
        _, left, m1, arrow, m2, right, _name = e
        for src, dst, mult, comp in ((left, right, m2, arrow.startswith("*")), (right, left, m1, False)):
            lo, up = bounds(mult)
            rows.append(("R", src, roles.get(f"{src}.{dst}", lower_first(dst)), dst, lo, num(up), int(comp)))
    for c, op, params in cfg.get("operations", []):
        rows.append(("O", c, op, params))
    return "".join("\t".join(map(str, r)) + "\n" for r in rows)


def ocl(script_rows, puml=DOMAIN, config=HERE / "roles.json"):
    """Runs a script (a list of command tuples) on the puml model; returns the output lines."""
    d = Path(tempfile.mkdtemp(prefix="oclkit_"))
    (d / "model.spec").write_text(spec(puml, config), encoding="utf-8")
    (d / "script.txt").write_text("".join("\t".join(map(str, r)) + "\n" for r in script_rows), encoding="utf-8")
    code, out, err = run([HERE / "OclTool.java"], [d / "model.spec", d / "script.txt"])
    if code:
        sys.exit(out + err)
    return out.splitlines()


def order(name, positions, seller="pizza", minimum=200):
    """Commands that create an order with items [(qty, price, product)]."""
    rows = [("OBJ", name, "Order"), ("SET", name, "number", name), ("SET", name, "status", "created"),
            ("OBJ", f"{name}-{seller}", "Merchant"), ("SET", f"{name}-{seller}", "minOrder", minimum),
            ("SET", name, "merchant", f"{name}-{seller}"),
            # the engine does not compute the derived /total itself (no derive rule), so set the value derivation would give
            ("SET", name, "total", sum(q * c for q, c, _g in positions))]
    for i, (qty, price, goods) in enumerate(positions, 1):
        p = f"{name}-i{i}"
        rows += [("OBJ", p, "OrderItem"), ("SET", p, "qty", qty), ("SET", p, "price", price)]
        if ("OBJ", f"product:{goods}", "Product") not in rows:
            rows += [("OBJ", f"product:{goods}", "Product"), ("SET", f"product:{goods}", "name", goods)]
        rows += [("SET", p, "product", f"product:{goods}"), ("ADD", name, "items", p)]
    return rows

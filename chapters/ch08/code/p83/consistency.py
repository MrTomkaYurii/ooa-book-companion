"""Section 8.3. Consistency check of the analysis model, the design and the code.

  python -I chapters/ch08/code/p83/consistency.py [code.py ...]   (default — chapters/ch08/code/p82/delivery.py)

Three levels of correspondence (model names camelCase ↔ code names snake_case):
  M↔C  domain model (domain_v6.puml, roles of contracts_v6.ct) ↔ classes and attributes of the code;
  D↔C  design interactions (design_v2_grasp.grasp): every received message ↔ a method of the code class;
  S↔C  specification: precondition names of the contracts ↔ lines of the code; postconditions and invariants ↔ checks.py.
Report: found / missing / extra for every level; conformance = found / (found + missing).
"""
import ast
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "chapters/ch08/code/p81"))
sys.stdout.reconfigure(encoding="utf-8")
import grasp_check as gc  # noqa: E402

P82 = ROOT / "chapters/ch08/code/p82"
DESIGN = ROOT / "chapters/ch08/code/p81/design_v2_grasp.grasp"
OCL = "\n".join(re.sub(r"--.*", "", ln) for ln in
                (ROOT / "chapters/ch07/code/p73/delivery_v7.ocl").read_text(encoding="utf-8").splitlines())
SKIP_ATTR = {"total", "amount"}                       # money values: derived /total of Order (method total_value()) and Payment.amount


def snake(name):
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    return s.lower()


def code_index(src):
    """Classes of the code: {class: {"attrs": set, "methods": set}} — attributes from self.x = … and dataclass fields."""
    tree = ast.parse(src)
    out = {}
    for c in tree.body:
        if not isinstance(c, ast.ClassDef):
            continue
        attrs, methods = set(), set()
        for n in c.body:
            if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
                attrs.add(n.target.id)
            if isinstance(n, ast.FunctionDef):
                methods.add(n.name)
                for x in ast.walk(n):
                    if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and x.value.id == "self" \
                            and isinstance(x.ctx, ast.Store):
                        attrs.add(x.attr)
        out[c.name] = {"attrs": attrs, "methods": methods}
    return out


def navigated():
    """Pairs (class, target class) between which design v2 sends messages (navigability of the association)."""
    d = gc.Design(DESIGN)
    return {(s["from"], s["to"]) for st in d.ops.values() for s in st}


def level_model(idx):
    """Model attributes must be in the code; roles only those the design traverses (navigability) or the code needs."""
    found, missing, unnavigated = [], [], []
    nav = navigated()
    for cls, attrs in gc.DOM["classes"].items():
        if cls in gc.DOM["datatypes"]:
            continue
        if cls not in idx:
            missing.append(f"class {cls}")
            continue
        have = idx[cls]["attrs"]
        for a in sorted(x for x in attrs if x not in SKIP_ATTR):
            (found if snake(a) in have or a in have else missing).append(f"{cls}.{a}")
        for (c, r), (_, _, _, tgt) in sorted(gc.MODEL.roles.items()):
            if c != cls:
                continue
            if snake(r) in have or r in have:
                found.append(f"{cls}.{r}")
            elif (cls, tgt) in nav:
                missing.append(f"{cls}.{r} (role)")
            else:
                unnavigated.append(f"{cls}.{r}")
    return found, missing, unnavigated


def level_design(idx):
    d = gc.Design(DESIGN)
    need = {}
    for op, steps in d.ops.items():
        for s in steps:
            if s["to"] == "System" or "«create»" in s["msg"]:
                continue
            m = snake(re.sub(r"\(.*", "", s["msg"]).strip())
            need.setdefault(s["to"], set()).add(m)
    found, missing, extra = [], [], []
    for cls, ms in sorted(need.items()):
        have = idx.get(cls, {"methods": set()})["methods"]
        for m in sorted(ms):
            (found if m in have else missing).append(f"{cls}.{m}")
        if cls in idx:
            extra += [f"{cls}.{m}" for m in sorted(have - ms) if not m.startswith("_")]
    return found, missing, extra


def level_spec(code_src, checks_src):
    pres = sorted({n for c in gc.CONTRACTS for n, *_ in c.pre})
    posts = sorted({n for c in gc.CONTRACTS for n, *_ in c.post})
    invs = sorted(set(re.findall(r"inv\s+([^\W\d][\wʼ]*)\s*:", OCL)))
    found, missing = [], []
    for n in pres:
        (found if f'"{n}"' in code_src or f"'{n}'" in code_src else missing).append(f"pre {n}")
    for n in posts + invs:
        (found if f'"{n}"' in checks_src or f"'{n}'" in checks_src else missing).append(n)
    return found, missing


def report(path):
    src = Path(path).read_text(encoding="utf-8")
    checks_src = (P82 / "checks.py").read_text(encoding="utf-8")
    idx = code_index(src)
    mf, mm, mu = level_model(idx)
    df, dm, de = level_design(idx)
    sf, sm = level_spec(src, checks_src)
    res = {"file": str(Path(path).name),
           "M↔C": {"found": len(mf), "missing": mm, "ends without navigation": mu},
           "D↔C": {"found": len(df), "missing": dm, "extra": de},
           "S↔C": {"found": len(sf), "missing": sm}}
    print(f"=== {Path(path).name}")
    for lvl, f, m in (("M↔C model ↔ code", mf, mm), ("D↔C design ↔ code", df, dm), ("S↔C specification ↔ code", sf, sm)):
        print(f"  {lvl}: found {len(f)}, missing {len(m)} — conformance {100 * len(f) / max(1, len(f) + len(m)):.1f} %")
        for x in m[:12]:
            print(f"      missing: {x}")
    print(f"  association ends without navigation (design decisions): {len(mu)} ({', '.join(mu)})")
    print(f"  code methods outside the design: {len(de)}" + (f" ({', '.join(de[:8])}{'…' if len(de) > 8 else ''})" if de else ""))
    return res


def main():
    files = sys.argv[1:] or [str(P82 / "delivery.py")]
    out = [report(f) for f in files]
    (HERE / "consistency.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

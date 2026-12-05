"""PlantUML domain model → Ecore, and OCL jobs for type checking with Eclipse OCL (section 7.1).

  python -I tools/puml2ecore.py <domain.puml> <contracts.ct> <out.ecore> [--money real|class]
      [--ocl in.ocl ... --contracts-ocl out_jobs.txt]

Transformation:
  classes → EClass; enumerations → EEnum; data types «dataType» (Money, Address, DateTime, OrderCode):
    --money class (default) — EClass, an attribute of a data type is a containment reference with its multiplicity;
    --money real            — Money → EDouble, other data types → EClass (assumption NC-1 of chapters 5–6);
  primitives Integer/Real/String/Boolean → EInt/EDouble/EString/EBoolean;
  associations → pairs of EReference with role names from the “roles:” block of the contracts file
    (composition → containment);
  system operations of the contracts → EOperation of the class “System”; a tuple parameter Sequence(Tuple(...))
    is represented by the auxiliary class “CartItem” (Ecore has no tuple types for parameters).
The jobs file (--jobs) holds separate OCL documents divided by a line “====”, one constraint each, so that an
error in one does not stop parsing the others: invariants and derivations of the OCL files and the pre- and
postconditions of the contracts.
"""
import argparse
import re
import sys
from pathlib import Path
from xml.sax.saxutils import quoteattr

sys.path.insert(0, str(Path(__file__).resolve().parent))
from model_evolution import parse_domain  # noqa: E402
from ssd_check import parse_contracts  # noqa: E402

W = r"[^\W\d][\wʼ]*"
NS = "http://lambert.book/delivery"
PRIM = {"Integer": "EInt", "Real": "EDouble", "String": "EString", "Boolean": "EBoolean"}
ECORE = "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//"


def bounds(m):
    m = m.strip()
    lo, _, hi = m.partition("..")
    if not hi:
        hi = lo
    lo = 0 if lo == "*" else int(lo)
    hi = -1 if hi in ("*", "n") else int(hi)
    return lo, hi


def build(dom, roles, contracts, money):
    vtypes = set(dom["datatypes"])
    classes = {c: dict(attrs) for c, attrs in dom["classes"].items()}
    feats = {c: [] for c in classes}
    for c, attrs in classes.items():
        for an, a in attrs.items():
            t = a["type"]
            lo, hi = bounds(a["mult"])
            if a.get("derived"):
                lo = 0
            if t in PRIM:
                feats[c].append(("attr", an, ECORE + PRIM[t], lo, hi, a.get("derived")))
            elif t == "Money" and money == "real":
                feats[c].append(("attr", an, ECORE + "EDouble", lo, hi, a.get("derived")))
            elif t in dom["enums"]:
                feats[c].append(("attr", an, "#//" + t, lo, hi, a.get("derived")))
            elif t in vtypes or t in classes:
                feats[c].append(("ref", an, "#//" + t, lo, hi, a.get("derived"), True, None))
    # associations with role names
    for line in roles:
        m = re.match(r"(" + W + r")\s*--\s*(" + W + r")\s*:\s*(" + W + r")\s*/\s*(" + W + r")", line)
        a, b, ra, rb = m.groups()
        x = next(x for x in dom["assocs"] if {x["a"], x["b"]} == {a, b})
        if x["a"] != a:
            a, b, ra, rb = b, a, rb, ra
        comp_a = x["kind"].startswith("*")        # “A *-- B”: A is the whole
        la, ha = bounds(x["ma"])
        lb, hb = bounds(x["mb"])
        feats[a].append(("ref", rb, "#//" + b, lb, hb, False, comp_a, ra))
        feats[b].append(("ref", ra, "#//" + a, la, ha, False, False, rb))
    # class “System” with the operations of the contracts
    ops = []
    aux = False
    for c in contracts:
        params = []
        for pn, pt in c.params:
            mm = re.match(r"(Sequence|Set|Bag)\((.*)\)$", pt)
            many = bool(mm)
            base = mm.group(2) if mm else pt
            if base.startswith("Tuple"):
                base = "CartItem"
                aux = True
            if base in PRIM:
                et = ECORE + PRIM[base]
            elif base in dom["enums"] or base in classes or base == "CartItem":
                et = "#//" + base
            else:
                et = ECORE + "EString"
            params.append((pn, et, -1 if many else 1))
        rt = "#//" + c.rtype if c.rtype else None
        ops.append((c.name, params, rt))
    return classes, feats, ops, aux


def to_ecore(dom, classes, feats, ops, aux, money):
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<ecore:EPackage xmi:version="2.0" xmlns:xmi="http://www.omg.org/XMI" '
           'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
           'xmlns:ecore="http://www.eclipse.org/emf/2002/Ecore" name="delivery" '
           f'nsURI="{NS}" nsPrefix="d">']
    for e, lits in dom["enums"].items():
        out.append(f'  <eClassifiers xsi:type="ecore:EEnum" name={quoteattr(e)}>')
        for i, l in enumerate(lits):
            out.append(f'    <eLiterals name={quoteattr(l)} value="{i}"/>')
        out.append("  </eClassifiers>")
    for c in classes:
        if c == "Money" and money == "real":
            continue
        out.append(f'  <eClassifiers xsi:type="ecore:EClass" name={quoteattr(c)}>')
        for f in feats[c]:
            if f[0] == "attr":
                _, n, t, lo, hi, der = f
                extra = ' volatile="true" transient="true" derived="true" changeable="false"' if der else ""
                out.append(f'    <eStructuralFeatures xsi:type="ecore:EAttribute" name={quoteattr(n)} '
                           f'lowerBound="{lo}" upperBound="{hi}" eType={quoteattr(t)}{extra}/>')
            else:
                _, n, t, lo, hi, der, cont, opp = f
                if t == "#//Money" and money == "real":
                    continue
                extra = ' containment="true"' if cont else ""
                extra += ' volatile="true" transient="true" derived="true" changeable="false"' if der else ""
                if opp:                       # opposite association end (two-way navigation)
                    extra += f' eOpposite={quoteattr(t + "/" + opp)}'
                out.append(f'    <eStructuralFeatures xsi:type="ecore:EReference" name={quoteattr(n)} '
                           f'lowerBound="{lo}" upperBound="{hi}" eType={quoteattr(t)}{extra}/>')
        out.append("  </eClassifiers>")
    if aux:
        out.append('  <eClassifiers xsi:type="ecore:EClass" name="CartItem">')
        out.append('    <eStructuralFeatures xsi:type="ecore:EReference" name="product" lowerBound="1" eType="#//Product"/>')
        out.append('    <eStructuralFeatures xsi:type="ecore:EAttribute" name="qty" lowerBound="1" '
                   f'eType="{ECORE}EInt"/>')
        out.append("  </eClassifiers>")
    out.append('  <eClassifiers xsi:type="ecore:EClass" name="System">')
    for name, params, rt in ops:
        rta = f" eType={quoteattr(rt)}" if rt else ""
        out.append(f'    <eOperations name={quoteattr(name)}{rta}>')
        for pn, et, up in params:
            uq = ' unique="false"' if up == -1 else ""
            out.append(f'      <eParameters name={quoteattr(pn)} upperBound="{up}"{uq} eType={quoteattr(et)}/>')
        out.append("    </eOperations>")
    out.append("  </eClassifiers>")
    out.append("</ecore:EPackage>")
    return "\n".join(out) + "\n"


def ocl_jobs(ocl_files, contracts):
    """Returns (prelude with the def definitions, jobs)."""
    jobs, prelude = [], []
    for f in ocl_files:
        txt = Path(f).read_text(encoding="utf-8")
        txt = "\n".join(re.sub(r"--.*", "", ln) for ln in txt.splitlines())
        txt = re.sub(r"\b(end)?package\b[^\n]*", "", txt)
        for blk in re.split(r"\bcontext\b", txt)[1:]:
            if re.match(r"\s*\S+\s+def\s*:", blk):
                d = "context " + " ".join(blk.split())
                prelude.append(d)
                jobs.append((f"{Path(f).name}: {blk.split()[0]} def", d))
                continue
            hm = re.match(r"\s*([^\n]*?)\s*(?=\b(?:inv|derive|init|pre|post|body)\b)", blk, re.S)
            head = hm.group(1).strip()
            parts = re.split(r"\b((?:inv|pre|post)\s+[^\W\d][\wʼ]*\s*:|derive\s*:|init\s*:|body\s*:)", blk[hm.end():])
            for i in range(1, len(parts), 2):
                kw, body = parts[i].strip(), " ".join(parts[i + 1].split())
                name = re.sub(r"\s*:$", "", kw)
                jobs.append((f"{Path(f).name}: {head} {name}", f"context {head}\n{kw} {body}"))
    for c in (contracts or []):
        sig = ", ".join(f"{pn} : {('Sequence(CartItem)' if 'Tuple' in pt else pt)}" for pn, pt in c.params)
        head = f"System::{c.name}({sig}) : " + (c.rtype if c.rtype else "OclVoid")
        for kind, lst in (("pre", c.pre), ("post", c.post)):
            for n, _, t, _ in lst:
                jobs.append((f"contract {c.name} {kind} {n}", f"context {head}\n{kind} {n}: {t}"))
    return prelude, jobs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("domain")
    ap.add_argument("contracts")
    ap.add_argument("out")
    ap.add_argument("--money", choices=["class", "real"], default="class")
    ap.add_argument("--ocl", nargs="*", default=[])
    ap.add_argument("--jobs")
    ap.add_argument("--no-ct-jobs", action="store_true", help="do not take pre/postconditions from the contracts file")
    a = ap.parse_args()
    dom = parse_domain(a.domain)
    roles, contracts, _ = parse_contracts(a.contracts)
    classes, feats, ops, aux = build(dom, roles, contracts, a.money)
    Path(a.out).write_text(to_ecore(dom, classes, feats, ops, aux, a.money), encoding="utf-8")
    print(f"Ecore: {a.out}: classes {len(classes) + 1 + aux}, enumerations {len(dom['enums'])}, operations of System {len(ops)}")
    if a.jobs:
        prelude, jobs = ocl_jobs(a.ocl, None if a.no_ct_jobs else contracts)
        pre = "\n".join(prelude)
        blocks = []
        for n, t in jobs:
            body = t if (n.endswith(" def") or not pre) else pre + "\n" + t
            blocks.append(f"# {n}\n{body}")
        Path(a.jobs).write_text("\n====\n".join(blocks) + "\n", encoding="utf-8")
        print(f"OCL jobs: {len(jobs)} → {a.jobs}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

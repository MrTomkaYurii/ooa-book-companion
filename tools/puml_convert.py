"""Conversion of a PlantUML domain model into other formats (section 2.4).

  python tools/puml_convert.py tsv  <model.puml>   — intermediate tabular format for PumlToXmi.java
  python tools/puml_convert.py mmd  <model.puml>   — Mermaid class diagram (classDiagram)

Parsing is the same as in check_domain_model.py and model_diff.py, so only model elements are taken into
account: classifiers, attributes (type, multiplicity, derivation), enumeration literals, associations
(multiplicities, composition, name). Packages, hidden links and styling are presentation, not model.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from check_domain_model import parse  # noqa: E402
from model_diff import ATTR_RE, bounds  # noqa: E402


def elements(path):
    classes, kinds, members, assocs = parse(path)
    result = []
    for c in classes:
        kind = {"enum": "enum", "enumeration": "enum", "dataType": "dataType"}.get(kinds[c], "class")
        result.append(("C", c, kind))
        for m in members[c]:
            if kind == "enum":
                result.append(("L", c, m))
                continue
            a = ATTR_RE.match(m)
            if a:
                lo, up = bounds(a.group(4))
                result.append(("A", c, a.group(2), a.group(3), lo, -1 if up == float("inf") else up,
                               int(a.group(1) == "/")))
    for left, m1, arrow, m2, right, name in assocs:
        result.append(("S", left, m1 or "1", arrow, m2 or "1", right, (name or "").strip(" <>")))
    return result


def to_tsv(path):
    return "\n".join("\t".join(map(str, e)) for e in elements(path)) + "\n"


def to_mermaid(path):
    els = elements(path)
    out = ["classDiagram"]
    for e in els:
        if e[0] == "C":
            body = [f"    <<{'enumeration' if e[2] == 'enum' else e[2]}>>"] if e[2] != "class" else []
            for x in els:
                if x[0] == "A" and x[1] == e[1]:
                    mult = "" if (x[4], x[5]) == (1, 1) else f" [{x[4]}..{'*' if x[5] == -1 else x[5]}]"
                    body.append(f"    {'/' if x[6] else ''}{x[2]} : {x[3]}{mult}")
                if x[0] == "L" and x[1] == e[1]:
                    body.append(f"    {x[2]}")
            out.append(f"  class {e[1]} {{")
            out += body
            out.append("  }")
    for e in els:
        if e[0] == "S":
            _, left, m1, arrow, m2, right, name = e
            rel = "*--" if arrow.startswith("*") else "--"
            out.append(f'  {left} "{m1}" {rel} "{m2}" {right} : {name}')
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    mode, src = sys.argv[1], sys.argv[2]
    sys.stdout.write(to_tsv(src) if mode == "tsv" else to_mermaid(src))

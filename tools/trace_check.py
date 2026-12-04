"""Traceability "analysis model -> design model -> code" for one use case.

Usage:
  python tools/trace_check.py <analysis.puml> <design.puml> <code.py>

For every analysis concept reports whether it has a counterpart in the design model and in the code;
for attributes, whether they are preserved (a derived attribute "/x" is looked up among operations);
for associations, how they are realised in the design (association/composition or a reference by an
identifier "x_id"). Also lists design classes with no analysis counterpart (design artefacts) and
differences between design and code (operations and attributes).
Names are compared ignoring case, "_" and spaces.
"""
import ast
import re
import sys
from pathlib import Path

CLASS_RE = re.compile(r'^\s*(?:abstract\s+)?(class|enum|interface)\s+"?([^\s"{<]+)"?\s*(?:<<\s*(\w+)\s*>>)?\s*(\{)?')
ASSOC_RE = re.compile(r'^\s*"?([^\s"]+)"?\s+(?:"[^"]*"\s+)?([*o<]?(?:-+|\.+)[*o>|]*)\s+(?:"[^"]*"\s+)?"?([^\s":]+)"?\s*(?::\s*(.+))?$')


def norm(s: str) -> str:
    return s.lower().replace("ʼ", "").replace("_", "").replace(" ", "").lstrip("/")


def parse_puml(path):
    classes, current, assocs = {}, None, []
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        if raw.lstrip().startswith("'"):
            continue
        line = raw.rstrip()
        if current:
            if line.strip() == "}":
                current = None
                continue
            member = line.strip()
            if not member:
                continue
            body = member.lstrip("+-#~ ").replace("{abstract}", "").strip()
            name = re.split(r"[\s:(]", body, maxsplit=1)[0]
            kind = "op" if "(" in body else ("lit" if classes[current]["kind"] == "enum" else "attr")
            classes[current]["members"].append((kind, name, member.startswith("/") or body.startswith("/")))
            continue
        m = CLASS_RE.match(line)
        if m:
            classes[m.group(2)] = {"kind": m.group(1), "stereo": m.group(3) or "", "members": []}
            if m.group(4):
                current = m.group(2)
            continue
        a = ASSOC_RE.match(line)
        if a and a.group(1) in classes and a.group(3) in classes and "hidden" not in line:
            assocs.append((a.group(1), a.group(2), a.group(3), (a.group(4) or "").strip()))
    return classes, assocs


def parse_code(path):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    out = {}
    for c in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
        attrs, ops = set(), set()
        for n in c.body:
            if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
                attrs.add(n.target.id)
            elif isinstance(n, ast.Assign):
                for t in n.targets:
                    if isinstance(t, ast.Name):
                        attrs.add(t.id)
            elif isinstance(n, ast.FunctionDef):
                if not n.name.startswith("__"):
                    ops.add(n.name)
                for x in ast.walk(n):
                    if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and x.value.id == "self" \
                            and isinstance(x.ctx, ast.Store):
                        attrs.add(x.attr.lstrip("_"))
        out[c.name] = {"attrs": {a.lstrip("_") for a in attrs}, "ops": ops}
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    an, an_as = parse_puml(sys.argv[1])
    pr, pr_as = parse_puml(sys.argv[2])
    code = parse_code(sys.argv[3])
    design_names = {norm(k): k for k in pr}
    code_names = {norm(k): k for k in code}
    stats = {"classes": 0, "in design": 0, "in code": 0, "attributes": 0, "attr kept": 0}

    print("1. Analysis model concepts")
    for name, c in an.items():
        stats["classes"] += 1
        p = design_names.get(norm(name))
        k = code_names.get(norm(name))
        stats["in design"] += bool(p)
        stats["in code"] += bool(k)
        attrs_out = []
        for kind, a, derived in c["members"]:
            if kind != "attr":
                continue
            stats["attributes"] += 1
            if p:
                pm = {norm(x[1]): x[0] for x in pr[p]["members"]}
                in_p = norm(a) in pm
                in_p_kind = pm.get(norm(a), "")
            else:
                in_p, in_p_kind = False, ""
            in_k = bool(k) and (norm(a) in {norm(x) for x in code[k]["attrs"] | code[k]["ops"]})
            stats["attr kept"] += in_p and in_k
            label_ = a
            if in_p and in_k:
                attrs_out.append(label_ + (" (operation)" if in_p_kind == "op" else ""))
            else:
                attrs_out.append(label_ + f" [design {'+' if in_p else '−'}, code {'+' if in_k else '−'}]")
        print(f"  {name}: design {'+' if p else '−'}, code {'+' if k else '−'}")
        if attrs_out:
            print(f"      attributes: {'; '.join(attrs_out)}")

    print("\n2. Analysis model associations")
    for a, rel, b, label in an_as:
        pa, pb = design_names.get(norm(a)), design_names.get(norm(b))
        how = "not realised within the use case"
        if pa and pb and any({x[0], x[2]} == {pa, pb} for x in pr_as):
            r = next(x for x in pr_as if {x[0], x[2]} == {pa, pb})
            how = "composition in the design" if "*" in r[1] else ("aggregation/association in the design" if "o" in r[1] else "association in the design")
        else:
            for src, dst in ((pa, b), (pb, a)):
                if src and any(norm(m[1]) == norm(dst) + "id" for m in pr[src]["members"]):
                    how = f"by identifier {src}.{norm(dst)}_id"
        print(f"  {a} {rel} {b} «{label.rstrip(' >')}»:\n      {how}")

    print("\n3. Design classes with no analysis counterpart (design artefacts)")
    for p, c in pr.items():
        if norm(p) not in {norm(x) for x in an}:
            print(f"  {p} «{c['stereo'] or c['kind']}» → code: {code_names.get(norm(p), '—')}")

    print("\n4. Design → code: operations and attributes")
    diffs = 0
    for p, c in pr.items():
        k = code_names.get(norm(p))
        if not k:
            print(f"  {p}: no such class in the code")
            diffs += 1
            continue
        for kind, m, _ in c["members"]:
            if kind == "lit":
                continue
            members_ = code[k]["ops"] if kind == "op" else code[k]["attrs"] | code[k]["ops"]
            if norm(m) not in {norm(x) for x in members_}:
                print(f"  {p}.{m} ({'operation' if kind == 'op' else 'attribute'}): missing in the code")
                diffs += 1
    for k in code:
        if norm(k) not in design_names and norm(k) not in {norm(x) for x in an}:
            print(f"  Code class outside the models: {k}")
            diffs += 1
    if not diffs:
        print("  no differences")

    print(f"\nSummary: analysis concepts {stats['classes']} (in design {stats['in design']}, in code {stats['in code']});\n"
          f"analysis attributes {stats['attributes']} (traced to code {stats['attr kept']}); "
          f"design→code differences {diffs}")


if __name__ == "__main__":
    main()

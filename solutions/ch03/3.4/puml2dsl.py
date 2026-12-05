"""Exercise 3.4-3. One Structurizr DSL model from three C4 diagrams in PlantUML.

  python solutions/ch03/3.4/puml2dsl.py

Elements with the same name merge into one model element. The script reports where different diagrams
describe the same element differently, which cannot happen in a DSL model. The resulting workspace.dsl
is checked with the official tool by solutions/common/structurizr_check.py.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from ad_check import C4, c4_elements  # noqa: E402

REL = re.compile(r'^\s*Rel\w*\(\s*(\w+)\s*,\s*(\w+)\s*(?:,\s*"([^"]*)")?(?:\s*,\s*"([^"]*)")?')
FILES = {"context": "c4_context.puml", "container": "c4_container_fixed.puml", "component": "c4_component.puml"}

decls, rels, ids = {}, {}, {}
for level, name in FILES.items():
    local = {}
    for line in (HERE / "arch" / name).read_text(encoding="utf-8").splitlines():
        m = C4.match(line)
        if m:
            kind, alias, title, extra = m.groups()
            local[alias] = title
            ids.setdefault(title, alias)
            decls.setdefault(title, {}).setdefault(level, (kind, extra or ""))
        r = REL.match(line)
        if r:
            a, b, label, tech = r.groups()
            rels.setdefault(level, []).append((local[a], local[b], label or "", tech or ""))

print("1. The same element on different diagrams")
shared = {t: d for t, d in decls.items() if len(d) > 1}
kinds_conflict = 0
for title, d in sorted(shared.items()):
    texts = {v[1] for v in d.values()}
    base_kinds = {v[0].replace("_Boundary", "").replace("_Ext", "") for v in d.values()}
    if len(texts) > 1 or len(base_kinds) > 1:
        kinds_conflict += 1
        print(f"   discrepancy «{title}»: " + "; ".join(f"{k}: {v[0]} «{v[1]}»" for k, v in d.items()))
print(f"   shared elements {len(shared)}, with differing descriptions {kinds_conflict}")

PLATFORM, ORDERS = "Delivery platform", "Order service"
people = [t for t, d in decls.items() if any(v[0].startswith("Person") for v in d.values())]
external = [t for t, d in decls.items() if any(v[0] == "System_Ext" for v in d.values())]
containers = [t for t, d in decls.items() if "container" in d and d["container"][0].startswith("Container")]
components = [t for t, d in decls.items() if "component" in d and d["component"][0].startswith("Component")]
q = lambda s: '"' + s.replace('"', "'") + '"'
out = ['workspace "Delivery platform" {', "    model {"]
out += [f"        {ids[t]} = person {q(t)}" for t in people]
out += [f'        {ids[t]} = softwareSystem {q(t)} "" "External"' for t in external]
out.append(f"        {ids.get(PLATFORM, 'platform')} = softwareSystem {q(PLATFORM)} {{")
for t in containers:
    tech = decls[t]["container"][1]
    head = f'            {ids[t]} = container {q(t)} "" {q(tech)}'
    if t == ORDERS:
        out.append(head + " {")
        out += [f'                {ids[c]} = component {q(c)} "" {q(decls[c]["component"][1])}' for c in components]
        out.append("            }")
    else:
        out.append(head)
out.append("        }")
seen, implied = set(), 0
level_order = ["component", "container", "context"]   # more specific relationships first: DSL infers the rest itself
parent = {c: ORDERS for c in components}
parent.update({c: PLATFORM for c in containers})


def up(t):
    chain = [t]
    while chain[-1] in parent:
        chain.append(parent[chain[-1]])
    return chain


for level in level_order:
    for a, b, label, tech in rels.get(level, []):
        if any((x, y) in seen for x in up(a) for y in up(b)):
            pass
        if (a, b) in seen:
            continue
        lower = any(a in up(x)[1:] or a == x for x, y in seen if b in up(y) and a in up(x)[1:])
        lower = lower or any(a in up(x) and b in up(y) and (x, y) != (a, b) for x, y in seen)
        if lower:
            implied += 1
            continue
        seen.add((a, b))
        out.append(f"        {ids[a]} -> {ids[b]} {q(label)}" + (f" {q(tech)}" if tech else ""))
out += ["    }", "    views {"]
# each view property on its own line: Structurizr DSL does not accept a one-line block
for kind, element, key, layout in (("systemContext", "platform", "Context", "lr"),
                                   ("container", "platform", "Containers", "tb"),
                                   ("component", ids[ORDERS], "OrdersComponents", "lr")):
    out += [f"        {kind} {element} {q(key)} {{", "            include *", f"            autolayout {layout}",
            "        }"]
out += ["    }", "}"]
(HERE / "workspace.dsl").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")

total = sum(len(v) for v in rels.values())
print("2. Conversion summary")
print(f"   element declarations in the three .puml: {sum(len(d) for d in decls.values())}; elements in the model: {len(decls)}")
print(f"   relationships in the three .puml: {total}; explicit in the model: {len(seen)}; "
      f"generalised from lower levels (inferred implicitly by DSL): {implied}")

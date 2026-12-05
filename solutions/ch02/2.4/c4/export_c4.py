"""Exercise 2.4-4. A teaching exporter of a subset of Structurizr DSL to PlantUML (a replacement of the official
`structurizr-cli export -format plantuml`, which is not included in the repository).

  python solutions/ch02/2.4/c4/export_c4.py

Only the constructs of workspace.dsl are supported: person, softwareSystem, container (nested), relations ->,
the systemContext and container views with `include *` and `!identifiers flat`. Relations with containers are lifted
to the system level in the context view (implied relationships). Then the script compares the dependencies with
Fig. 2.15 and checks how many lines a context rename changes in the source and in the derived views.
"""
import difflib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
JAR = Path(os.environ.get("OOA_TOOLCHAINS", ROOT.parent / "tools" / "vendor")) / "plantuml.jar"
ELEMENT = re.compile(r'^(\S+) = (person|softwareSystem|container) "([^"]+)"')
RELATION = re.compile(r'^(\S+) -> (\S+) "([^"]+)"')


def parse(text):
    els, rels, stack = {}, [], []
    for line in text.splitlines():
        s = line.strip()
        m = ELEMENT.match(s)
        if m:
            parent = next((x for x in reversed(stack) if x), None)
            els[m.group(1)] = {"kind": m.group(2), "name": m.group(3), "parent": parent}
        r = RELATION.match(s)
        if r:
            rels.append((r.group(1), r.group(2), r.group(3)))
        if s.endswith("{"):
            stack.append(m.group(1) if m else None)
        elif s == "}":
            stack.pop()
    return els, rels


def view(els, rels, level, system):
    def lift(x):
        return els[x]["parent"] if level == "Context" and els[x]["parent"] else x

    edges = []
    for a, b, label in rels:
        e = (lift(a), lift(b), label)
        if e[0] != e[1] and e not in edges:
            if level == "Context" and any(x[:2] == e[:2] for x in edges):
                continue
            edges.append(e)
    used = {x for e in edges for x in e[:2]}

    def node(k):
        kw = {"person": "actor", "softwareSystem": "rectangle", "container": "component"}[els[k]["kind"]]
        return f'{kw} "{els[k]["name"]}" as {k}'

    out = [f"@startuml c4_{level.lower()}", "skinparam monochrome true", "skinparam shadowing false"]
    if level == "Containers":
        out.append(f'rectangle "{els[system]["name"]}" {{')
        out += ["  " + node(k) for k in els if els[k]["parent"] == system]
        out.append("}")
        out += [node(k) for k in els if k in used and not els[k]["parent"]]
    else:
        out += [node(k) for k in els if k in used]
    out += [f"{a} --> {b} : {label}" for a, b, label in edges]
    return "\n".join(out + ["@enduml"]) + "\n", edges


def changed(a, b):
    return sum(1 for l in difflib.unified_diff(a.splitlines(), b.splitlines(), lineterm="", n=0)
               if l[:1] in "+-" and not l.startswith(("+++", "---")))


def fig215(els):
    """Dependencies between the contexts of Fig. 2.15: through an interface (K ..> I with its provider) and subscriptions."""
    text = (ROOT / "chapters/ch02/code/p23/models/contexts.puml").read_text(encoding="utf-8")
    names = {m.group(2): m.group(1) for m in re.finditer(r'^(?:component|interface) "([^"]+)" as (\w+)', text, re.M)}
    provider = {m.group(2): m.group(1) for m in re.finditer(r"^(\w+) -up- (\w+)", text, re.M)}
    deps = set()
    for m in re.finditer(r"^(\w+) \.\.> (\w+) : <<(use|subscription)>>[ ]*(\S*)", text, re.M):
        src, dst, kind, event = m.groups()
        if kind == "use":
            deps.add((names[src], names[provider[dst]], names[dst]))
        else:
            deps.add((names[src], names[dst], "subscription: " + event))
    return deps


dsl = (HERE / "workspace.dsl").read_text(encoding="utf-8")
els, rels = parse(dsl)
for level in ("Context", "Containers"):
    puml, edges = view(els, rels, level, "platform")
    (HERE / f"c4_{level.lower()}.puml").write_text(puml, encoding="utf-8")
    print(f"View {level}: relations {len(edges)}")
r = subprocess.run(["java", "-Djava.awt.headless=true", "-jar", str(JAR), "-charset", "UTF-8", "-tpng",
                    str(HERE / "c4_context.puml"), str(HERE / "c4_containers.puml")], capture_output=True)
print("PlantUML rendering:", "successful" if r.returncode == 0 else r.stderr.decode("utf-8", "replace"))

mine = {(els[a]["name"], els[b]["name"], lab) for a, b, lab in rels
        if els[a]["kind"] == els[b]["kind"] == "container"}
ref = fig215(els)
print(f"Dependencies between contexts: Fig. 2.15 — {len(ref)}, C4 — {len(mine)},  "
      f"only in Fig. 2.15 — {len(ref - mine)}, only in C4 — {len(mine - ref)}")

# renaming the context "Delivery" → "Logistics": only the name in the declaration changes
new = dsl.replace('delivery = container "Delivery"', 'delivery = container "Logistics"')
n_els, n_rels = parse(new)
print(f"Renaming 'Delivery' → 'Logistics': DSL lines changed {changed(dsl, new) // 2}")
for level in ("Context", "Containers"):
    a, b = view(els, rels, level, "platform")[0], view(n_els, n_rels, level, "platform")[0]
    print(f"  view {level}: lines changed {changed(a, b) // 2} (generated, not edited by hand)")
fig = (ROOT / "chapters/ch02/code/p23/models/contexts.puml").read_text(encoding="utf-8")
print(f"  Fig. 2.15 (a separate diagram): the component declaration line has to be edited by hand separately; "
      f"lines containing 'Delivery': {sum('Delivery' in l for l in fig.splitlines())}")
print("  names of interfaces and events and the identifier `delivery` do not change by themselves: 'DeliveryCompleted' stays in the relation label")

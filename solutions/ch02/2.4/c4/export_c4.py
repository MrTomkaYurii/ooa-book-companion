"""Завдання 2.4-4. Навчальний експортер підмножини Structurizr DSL у PlantUML (заміна офіційного
`structurizr-cli export -format plantuml`, який у репозиторій не входить).

  python solutions/ch02/2.4/c4/export_c4.py

Підтримано лише конструкції workspace.dsl: person, softwareSystem, container (вкладений), зв’язки ->,
подання systemContext і container з `include *` та `!identifiers flat`. Зв’язки з контейнерами в поданні
контексту піднімаються на рівень системи (неявні зв’язки). Далі скрипт порівнює залежності з рис. 2.15
і перевіряє, скільки рядків змінює перейменування контексту в джерелі й у похідних поданнях.
"""
import difflib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ТУТ = Path(__file__).resolve().parent
КОРІНЬ = ТУТ.parents[3]
JAR = Path(os.environ.get("OOA_TOOLCHAINS", КОРІНЬ.parent / "tools" / "vendor")) / "plantuml.jar"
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
    """Залежності між контекстами рис. 2.15: через інтерфейс (К ..> І, якому відповідає надавач) і підписки."""
    text = (КОРІНЬ / "chapters/ch02/code/p23/models/contexts.puml").read_text(encoding="utf-8")
    names = {m.group(2): m.group(1) for m in re.finditer(r'^(?:component|interface) "([^"]+)" as (\w+)', text, re.M)}
    provider = {m.group(2): m.group(1) for m in re.finditer(r"^(\w+) -up- (\w+)", text, re.M)}
    deps = set()
    for m in re.finditer(r"^(\w+) \.\.> (\w+) : <<(use|підписка)>>[ ]*(\S*)", text, re.M):
        src, dst, kind, event = m.groups()
        if kind == "use":
            deps.add((names[src], names[provider[dst]], names[dst]))
        else:
            deps.add((names[src], names[dst], "підписка: " + event))
    return deps


dsl = (ТУТ / "workspace.dsl").read_text(encoding="utf-8")
els, rels = parse(dsl)
for level in ("Context", "Containers"):
    puml, edges = view(els, rels, level, "platform")
    (ТУТ / f"c4_{level.lower()}.puml").write_text(puml, encoding="utf-8")
    print(f"Подання {level}: зв’язків {len(edges)}")
r = subprocess.run(["java", "-Djava.awt.headless=true", "-jar", str(JAR), "-charset", "UTF-8", "-tpng",
                    str(ТУТ / "c4_context.puml"), str(ТУТ / "c4_containers.puml")], capture_output=True)
print("Рендеринг PlantUML:", "успішно" if r.returncode == 0 else r.stderr.decode("utf-8", "replace"))

mine = {(els[a]["name"], els[b]["name"], lab) for a, b, lab in rels
        if els[a]["kind"] == els[b]["kind"] == "container"}
ref = fig215(els)
print(f"Залежності між контекстами: рис. 2.15 — {len(ref)}, C4 — {len(mine)}, "
      f"лише на рис. 2.15 — {len(ref - mine)}, лише в C4 — {len(mine - ref)}")

# перейменування контексту «Доставка» → «Логістика»: змінюється лише назва в оголошенні
new = dsl.replace('delivery = container "Доставка"', 'delivery = container "Логістика"')
n_els, n_rels = parse(new)
print(f"Перейменування «Доставка» → «Логістика»: рядків DSL змінено {changed(dsl, new) // 2}")
for level in ("Context", "Containers"):
    a, b = view(els, rels, level, "platform")[0], view(n_els, n_rels, level, "platform")[0]
    print(f"  подання {level}: рядків змінено {changed(a, b) // 2} (генерується, вручну не редагується)")
fig = (КОРІНЬ / "chapters/ch02/code/p23/models/contexts.puml").read_text(encoding="utf-8")
print(f"  рис. 2.15 (окрема діаграма): рядок оголошення компонента треба правити вручну окремо; "
      f"рядків зі словом «Доставка»: {sum('Доставка' in l or 'Доставку' in l for l in fig.splitlines())}")
print("  назви інтерфейсів, подій і ідентифікатор `delivery` не змінюються самі: «ДоставкуЗавершено» лишається в мітці зв’язку")

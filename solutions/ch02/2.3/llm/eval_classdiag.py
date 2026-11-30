"""Завдання 2.3-5. Оцінювання діаграми класів PlantUML для order.py (згенерованої LLM або засобом) щодо коду
й автомата станів рис. 2.14.

  python solutions/ch02/2.3/llm/eval_classdiag.py <діаграма.puml> [...]
  python solutions/ch02/2.3/llm/eval_classdiag.py --baseline      # згенерувати еталон baseline_ast.puml з коду

Метрики (як у [27] — синтаксична коректність, повнота сутностей; плюс поведінка):
  синтаксис         — PlantUML -checkonly;
  сутності (recall) — частка класів/переліків коду (СтатусЗамовлення, Замовлення, НедопустимийПерехід), присутніх на діаграмі;
  вигадані          — класифікатори на діаграмі, яких немає в коді;
  стани             — частка 6 літералів СтатусЗамовлення;
  переходи          — частка 8 переходів автомата, відображених на діаграмі хоч якось (подія поруч із станами в примітці);
  події             — частка 6 різних подій автомата, згаданих на діаграмі.
"""
import ast
import os
import re
import subprocess
import sys
from pathlib import Path

ТУТ = Path(__file__).resolve().parent
КОРІНЬ = ТУТ.parents[3]
P23 = КОРІНЬ / "chapters/ch02/code/p23"
sys.path.insert(0, str(КОРІНЬ / "tools"))
from model_ci import puml_transitions  # noqa: E402

JAR = Path(os.environ.get("OOA_TOOLCHAINS", КОРІНЬ.parent / "tools" / "vendor")) / "plantuml.jar"


def код():
    tree = ast.parse((P23 / "order.py").read_text(encoding="utf-8"))
    класи = {c.name: c for c in tree.body if isinstance(c, ast.ClassDef)}
    return tree, класи


def baseline():
    """Детермінований зворотний інжиніринг: AST → діаграма класів (те, що бачить статичний аналіз)."""
    tree, класи = код()
    рядки = ["@startuml baseline_ast", "' Згенеровано з order.py обходом AST (без LLM) — еталон «структура без поведінки»"]
    for name, c in класи.items():
        bases = [b.id for b in c.bases if isinstance(b, ast.Name)]
        if "Enum" in bases:
            рядки.append(f"enum {name} {{")
            рядки += [f"  {s.targets[0].id}" for s in c.body if isinstance(s, ast.Assign)]
        else:
            рядки.append(f"class {name} {{")
            attrs = sorted({t.attr for f in c.body if isinstance(f, ast.FunctionDef) for n in ast.walk(f)
                            if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Attribute)})
            рядки += [f"  {a}" for a in attrs]
            рядки += [f"  {f.name}({', '.join(a.arg for a in f.args.args[1:])})" for f in c.body
                      if isinstance(f, ast.FunctionDef) and not f.name.startswith("__")]
        рядки.append("}")
        for b in bases:
            if b in ("Exception",):
                рядки.append(f"class {b}")
                рядки.append(f"{b} <|-- {name}")
    рядки += ["Замовлення --> СтатусЗамовлення : статус", "Замовлення ..> НедопустимийПерехід : <<raise>>",
              "note right of Замовлення : ПЕРЕХОДИ — словник (стан, подія) → стан на рівні модуля", "@enduml"]
    f = ТУТ / "baseline_ast.puml"
    f.write_text("\n".join(рядки) + "\n", encoding="utf-8")
    return f


def оцінити(path):
    text = Path(path).read_text(encoding="utf-8")
    r = subprocess.run(["java", "-Djava.awt.headless=true", "-jar", str(JAR), "-checkonly", "-charset", "UTF-8", str(path)],
                       capture_output=True, text=True)
    _, класи = код()
    на_діаграмі = set(re.findall(r"^\s*(?:abstract\s+)?(?:class|enum|interface)\s+\"?([^\s\"{<]+)", text, re.M))
    ігнор = {"Exception", "Enum", "dict"}
    recall = len(на_діаграмі & set(класи)) / len(класи)
    вигадані = sorted(на_діаграмі - set(класи) - ігнор)
    літерали = [s.targets[0].id for s in класи["СтатусЗамовлення"].body if isinstance(s, ast.Assign)]
    значення = {s.targets[0].id: s.value.value for s in класи["СтатусЗамовлення"].body if isinstance(s, ast.Assign)}
    стани = sum(1 for l in літерали if l in text or значення[l] in text) / len(літерали)
    переходи = puml_transitions(P23 / "models/order_states.puml")
    події = sorted({e for _, e, _ in переходи})
    є_подія = sum(1 for e in події if e in text) / len(події)
    рядки_з_переходами = 0
    for s, e, t in переходи:
        if any(e in l and (s in l or t in l or s.upper() in l or t.upper() in l) for l in text.splitlines()):
            рядки_з_переходами += 1
    print(f"== {Path(path).name}")
    print(f"  синтаксис PlantUML: {'OK' if r.returncode == 0 else 'ПОМИЛКА'}")
    print(f"  сутності (recall): {recall:.2f} ({len(на_діаграмі & set(класи))}/{len(класи)}); вигадані: {вигадані or '—'}")
    print(f"  стани (літерали): {стани:.2f}; події: {є_подія:.2f}; переходи: {рядки_з_переходами}/{len(переходи)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    files = [baseline()] if "--baseline" in sys.argv else [Path(p) for p in sys.argv[1:]]
    for f in files:
        оцінити(f)

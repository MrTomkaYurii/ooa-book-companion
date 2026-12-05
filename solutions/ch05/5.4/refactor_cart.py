"""Exercise 5.4-4. The "extract class" refactoring (Cart).

FOR UKRAINIAN TEXT: the glossary check needs the Ukrainian glossary, so the artefacts and output stay Ukrainian.

Завдання 5.4-4. Рефакторинг «Виділити клас» (Кошик) на моделі v4 з перевірками на кожному кроці.

  python solutions/ch05/5.4/refactor_cart.py

Крок 0 — базовий стан; крок 1 — лише модель предметної області (проміжна перевірка); крок 2 — поширення
на глосарій, вимоги й OCL; далі порівняння версій і регресія сценаріїв.
"""
import difflib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P43, P54 = ROOT / "chapters/ch04/code/p43-uk", ROOT / "chapters/ch05/code/p54-uk"
OUT = HERE / "cart"
OUT.mkdir(exist_ok=True)
sys.stdout.reconfigure(encoding="utf-8")


def read(p):
    return p.read_text(encoding="utf-8")


def sub(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def write(name, text):
    (OUT / name).write_text(text, encoding="utf-8", newline="\n")
    return OUT / name


base = {"domain.puml": read(P54 / "domain_v4.puml"), "glossary.csv": read(P54 / "glossary_v3.csv"),
        "requirements.json": read(P54 / "requirements_v5.json"), "rules.ocl": read(P54 / "delivery_v2.ocl"),
        "uc_specs.md": read(HERE / "frozen-uk/uc_specs_v4.md"), "stories.feature": read(HERE / "frozen-uk/stories_v3.feature"),
        "order_states.puml": read(P54 / "order_states_v5.puml")}
new = dict(base)
new["domain.puml"] = sub(base["domain.puml"], "class Замовлення {\n", """class Кошик {
  оновлено : ДатаЧас
  /сума : Гроші
}
class ПозиціяКошика {
  кількість : Integer
}
class Замовлення {
""")
new["domain.puml"] = sub(new["domain.puml"], "Замовлення \"0..*\" -- \"1\" Продавець : розміщене в >\n",
    "Замовлення \"0..*\" -- \"1\" Продавець : розміщене в >\n"
    "Клієнт \"1\" -- \"0..1\" Кошик : збирає >\n"
    "Кошик \"1\" *-- \"0..*\" ПозиціяКошика : містить в кошику >\n"
    "ПозиціяКошика \"0..*\" -- \"1\" Товар : обраний >\n")
rows = new["glossary.csv"].splitlines()
i = next(k for k, r in enumerate(rows) if r.startswith("Кошик;"))
fields = rows[i].split(";")
fields[7] = "клас:Кошик"
rows[i] = ";".join(fields)
rows.append("ПозиціяКошика;клас;Рядок кошика з обраним товаром і кількістю, ціна якого ще не зафіксована;;"
            "Замовлення;інтервʼю: власник продукту (сесія 1);погоджено;клас:ПозиціяКошика")
rows.append("Час оновлення кошика;атрибут;Момент останньої зміни складу кошика клієнтом;;Замовлення;"
            "модель: domain_v5;погоджено;атрибут:Кошик.оновлено, атрибут:Кошик.сума, атрибут:ПозиціяКошика.кількість")
new["glossary.csv"] = "\n".join(rows) + "\n"
req = json.loads(base["requirements.json"])
for r in req["системні_вимоги"]:
    if r["id"] == "СВ-01":
        r["трасування"] = r["трасування"] + ["клас:Кошик", "клас:ПозиціяКошика"]
new["requirements.json"] = json.dumps(req, ensure_ascii=False, indent=1) + "\n"
new["rules.ocl"] = sub(base["rules.ocl"], "endpackage", """context Кошик
inv К1_товариОдногоПродавця:
    self.позиціяКошика->collect(п | п.товар.продавець)->asSet()->size() <= 1

endpackage""") if "endpackage" in base["rules.ocl"] else base["rules.ocl"] + """
context Кошик
inv К1_товариОдногоПродавця:
    self.позиціяКошика->collect(п | п.товар.продавець)->asSet()->size() <= 1
"""

paths = {k: write("before_" + k, v) for k, v in base.items()}
UC = [P43 / "uc_v3_client.puml", P43 / "uc_v3_seller_courier.puml"]
rel = "../../../../chapters/ch05/code/p54-uk/"


def relocate(text):
    r = json.loads(text)
    for k in ("предметна_область", "автомат", "ocl", "adr"):
        r["моделі"][k] = str((P54 / r["моделі"][k]).resolve())
    r["моделі"]["c4"] = [str((P54 / x).resolve()) for x in r["моделі"]["c4"]]
    return json.dumps(r, ensure_ascii=False)


def tool(name, *args):
    r = subprocess.run([sys.executable, str(ROOT / "tools" / name), *map(str, args)], capture_output=True, encoding="utf-8")
    return r.stdout if r.stdout else r.stderr


def state(files, label):
    import tempfile
    d = Path(tempfile.mkdtemp())
    for k, v in files.items():
        (d / k).write_text(v, encoding="utf-8")
    (d / "req_abs.json").write_text(relocate(files["requirements.json"]), encoding="utf-8")
    evo = tool("model_evolution_uk.py", "check", "--domain", d / "domain.puml", "--sm", d / "order_states.puml", "--ocl",
               d / "rules.ocl", "--req", d / "req_abs.json", "--glossary", d / "glossary.csv",
               "--accepted", P54 / "inconsistency_log.txt")
    gl = tool("glossary_check_uk.py", d / "glossary.csv", d / "req_abs.json", d / "uc_specs.md", d / "stories.feature",
              "--models", d / "domain.puml", d / "order_states.puml")
    dm = tool("frozen-uk/check_domain_model.py", d / "domain.puml")
    print(f"== {label}")
    print("   check_domain_model: " + dm.strip().splitlines()[-1])
    print("   model_evolution:    " + evo.strip().splitlines()[-1])
    print("   glossary_check:     " + gl.strip().splitlines()[-1])
    for line in (evo + gl).splitlines():
        if line.startswith("      ") and not line.strip().startswith("[прийнято"):
            print("      " + line.strip()[:140])
    return d


state(base, "крок 0: базовий стан (v4)")
state(dict(base, **{"domain.puml": new["domain.puml"]}), "крок 1: змінено лише модель предметної області")
state(new, "крок 2: зміну поширено на глосарій, вимоги й OCL")
for k, v in new.items():
    write(k, v)
for p in paths.values():
    p.unlink()
write("domain_v4_base.puml", base["domain.puml"])
print("== порівняння версій")
print(tool("model_evolution_uk.py", "diff", OUT / "domain_v4_base.puml", OUT / "domain.puml").rstrip())
print("== регресія сценаріїв для обох значень спосібОплати (з фільтром передумов із preconditions.py)")
source = read(HERE / "frozen-uk/preconditions_uk.py")
scope = {"re": __import__("re")}
exec(source[source.index("def applicable("):source.index("for value in (")], scope)
for value in ("картка", "готівка"):
    for kind, f in (("uc", "uc_specs.md"), ("stories", "stories.feature")):
        text, dropped = scope["applicable"](new[f], value)
        target = Path(__import__("tempfile").mkdtemp()) / f
        target.write_text(text, encoding="utf-8")
        out = tool("spec_check_uk.py", kind, target, P54 / "requirements_v5.json", OUT / "order_states.puml", *UC,
                   "--var", f"спосібОплати={value}")
        print(f"   {value:<8} {kind}: вилучено незастосовних {dropped}; " + "; ".join(x for x in out.splitlines() if x.startswith(("Виконання", "Підсумок"))))
print("== змінені артефакти (рядків: додано + вилучено)")
changed = 0
for k in base:
    n = sum(1 for l in difflib.unified_diff(base[k].splitlines(), new[k].splitlines(), lineterm="", n=0)
            if l[:1] in "+-" and not l.startswith(("+++", "---")))
    changed += bool(n)
    print(f"   {k:<20}{n:>4}")
print(f"   артефактів змінено {changed} з {len(base)}")

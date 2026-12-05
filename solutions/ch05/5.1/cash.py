"""Exercise 5.1-4. Defect GR10 (cash): (a) remove cash from the iteration; (b) add a path in the state machine.

FOR UKRAINIAN TEXT: the experiment analyses a Ukrainian glossary and Ukrainian project texts, so inputs, rules and output stay Ukrainian.

Завдання 5.1-4. Дефект ДГ10 (готівка): (а) вилучити готівку з ітерації; (б) додати шлях автомата.

  python solutions/ch05/5.1/cash.py

Обидва варіанти будуються з артефактів версії 4 (вимоги, специфікації, історії, автомат, глосарій v2,
модель v3); у варіанті (б) із книжкової версії 5 беруться лише зміни, повʼязані з готівкою.
"""
import difflib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P43, P51, P54 = (ROOT / x for x in ("chapters/ch04/code/p43-uk", "chapters/ch05/code/p51-uk", "chapters/ch05/code/p54-uk"))
sys.stdout.reconfigure(encoding="utf-8")


def read(p):
    return p.read_text(encoding="utf-8")


def replace(text, old, new, count=1):
    assert text.count(old) == count, (old, text.count(old))
    return text.replace(old, new)


base = {"requirements.json": read(P43 / "requirements_v4.json"), "uc_specs.md": read(P43 / "uc_specs_v2.md"),
        "stories.feature": read(P43 / "stories_v2.feature"), "order_states.puml": read(P43 / "order_states_v4.puml"),
        "glossary.csv": read(P51 / "glossary_v2.csv"), "domain.puml": read(P51 / "domain_v3.puml")}

# спільне для обох: відносні шляхи моделей у вимогах
req = json.loads(base["requirements.json"])
rel = "../../../../chapters/ch04/code/p43-uk/"
req["моделі"]["автомат"] = "order_states.puml"
req["моделі"]["предметна_область"] = "domain.puml"
for k in ("ocl", "adr"):
    req["моделі"][k] = rel + req["моделі"][k]
req["моделі"]["c4"] = [rel + x for x in req["моделі"]["c4"]]
dump = lambda d: json.dumps(d, ensure_ascii=False, indent=1) + "\n"
base["requirements.json"] = dump(req)

# ---------- (а) готівку вилучено ----------
a = dict(base)
a["glossary.csv"] = replace(a["glossary.csv"], "Засіб розрахунку, обраний клієнтом: картка, готівка чи гаманець",
                            "Засіб онлайн-розрахунку, обраний клієнтом: картка чи гаманець")
a["domain.puml"] = replace(a["domain.puml"], "\n  готівка\n", "\n")

# ---------- (б) шлях для готівкових замовлень ----------
b = dict(base)
sm = b["order_states.puml"]
sm = replace(sm, "створено --> скасовано : after(15 хв)\n",
             "створено --> готується : продавецьПрийняв [спосібОплати = готівка]\n"
             "створено --> скасовано : after(15 хв) [спосібОплати <> готівка]\n")
sm = replace(sm, "переданоКурʼєру --> доставлено : підтвердитиДоставку\n",
             "переданоКурʼєру --> доставлено : підтвердитиДоставку [спосібОплати = готівка] / зафіксуватиОплатуГотівкою\n"
             "переданоКурʼєру --> доставлено : підтвердитиДоставку [спосібОплати <> готівка]\n")
b["order_states.puml"] = sm
v5 = json.loads(read(P54 / "requirements_v5.json"))
r5 = {r["id"]: r for r in v5["системні_вимоги"]}
needs5 = {r["id"]: r for r in v5["вимоги_зацікавлених_сторін"]}
reqb = json.loads(b["requirements.json"])
known = {r["id"] for r in reqb["вимоги_зацікавлених_сторін"]}
for key in ("СВ-26", "СВ-27"):
    new = json.loads(json.dumps(r5[key]))
    new["трасування"] = [t for t in new["трасування"] if not t.startswith(("атрибут:Замовлення.спосібОплати", "ocl:Г1"))]
    reqb["системні_вимоги"].append(new)
    if new["батьківська"] not in known:
        reqb["вимоги_зацікавлених_сторін"].append(needs5[new["батьківська"]])
        known.add(new["батьківська"])
for r in reqb["системні_вимоги"]:
    if r["id"] == "СВ-04":
        r["текст"] = r5["СВ-04"]["текст"]
b["requirements.json"] = dump(reqb)
specs3 = read(P54 / "uc_specs_v3.md")
cash_ext = specs3[specs3.index("5а. Клієнт обрав оплату готівкою:"):specs3.index("Вимоги: СВ-11, СВ-25, СВ-27")]
b["uc_specs.md"] = replace(b["uc_specs.md"], "Вимоги: СВ-11, СВ-25\n", cash_ext + "Вимоги: СВ-11, СВ-25, СВ-27\n")
b["uc_specs.md"] = replace(b["uc_specs.md"], "неоплачене замовлення через 15 хв переходить",
                           "неоплачене замовлення з онлайн-оплатою через 15 хв переходить")
g = b["glossary.csv"]
for old, new in (("Особа, що перевозить оплачені замовлення", "Особа, що перевозить замовлення"),
                 ("Доручення курʼєру привезти оплачене замовлення", "Доручення курʼєру привезти прийняте замовлення"),
                 ("Запис про списання коштів з клієнта за конкретне замовлення",
                  "Запис про отримання коштів від клієнта за конкретне замовлення — онлайн або готівкою під час вручення")):
    g = replace(g, old, new)
EOL = chr(10)
g = replace(g, "атрибут:Платіж.спосіб" + EOL, "атрибут:Платіж.спосіб, атрибут:Замовлення.спосібОплати" + EOL)
b["glossary.csv"] = g
b["domain.puml"] = replace(b["domain.puml"], "class Замовлення {\n", "class Замовлення {\n  спосібОплати : СпосібОплати\n")

UC = [P43 / "uc_v3_client.puml", P43 / "uc_v3_seller_courier.puml"]


def tool(name, *args):
    r = subprocess.run([sys.executable, str(ROOT / "tools" / name), *map(str, args)], capture_output=True, encoding="utf-8")
    return r.stdout if r.stdout else r.stderr


for code, title, files in (("a", "(а) готівку вилучено", a), ("b", "(б) шлях для готівки", b)):
    d = HERE / f"cash_{code}"
    d.mkdir(exist_ok=True)
    for name, text in files.items():
        (d / name).write_text(text, encoding="utf-8", newline="\n")
    report = []
    report.append("== glossary_check\n" + tool("glossary_check_uk.py", d / "glossary.csv", d / "requirements.json",
                  d / "uc_specs.md", d / "stories.feature", "--models", d / "domain.puml", d / "order_states.puml"))
    report.append("== req_check\n" + tool("req_check_uk.py", d / "requirements.json"))
    values = ["картка", "гаманець"] if code == "a" else ["картка", "готівка"]
    for value in values:
        for kind, f in (("uc", "uc_specs.md"), ("stories", "stories.feature")):
            report.append(f"== spec_check {kind}, спосібОплати={value}\n" + tool(
                "spec_check_uk.py", kind, d / f, d / "requirements.json", d / "order_states.puml", *UC,
                "--var", f"спосібОплати={value}"))
    (d / "report.out.txt").write_text("\n".join(report), encoding="utf-8", newline="\n")
    print(f"===== {title}")
    for block in report:
        lines = block.splitlines()
        keep = [x for x in lines if x.startswith(("Підсумок", "Виконання")) or x.startswith("[НІ")
                or (x.startswith("      ") and not x.startswith("      УС")) or x.strip().startswith("[НІ ] U")]
        print(lines[0])
        for x in keep:
            print("   " + x.strip()[:200])
    print("-- обсяг змін щодо версії 4 (змінених рядків: додано + вилучено)")
    total = 0
    for name, text in files.items():
        diff = [l for l in difflib.unified_diff(base[name].splitlines(), text.splitlines(), lineterm="", n=0)
                if l[:1] in "+-" and not l.startswith(("+++", "---"))]
        total += len(diff)
        print(f"   {name:<20}{len(diff):>4}")
    print(f"   {'разом':<20}{total:>4}; змінених артефактів {sum(base[n] != files[n] for n in files)} з {len(files)}")

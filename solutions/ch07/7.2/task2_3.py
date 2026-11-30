"""Завдання 7.2-2 (годинник у моделі) і 7.2-3 (операція-запит сплачено()).

  python solutions/ch07/7.2/task2_3.py   (кілька хвилин: три повні мутаційні аналізи)
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit import HERE, P72, analyse, cs, summary  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
CT, OCL = P72 / "contracts_v5.ct", P72 / "delivery_v6.ocl"


def sub(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def write(path, text):
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def verdicts(rows):
    return {(kind, op, text): bool(rules) for kind, op, _, text, rules in rows}


def show(title, base, rows):
    line, alive = summary(rows)
    print(f"{title}: зауважень у вихідній версії {len(base)}; {line}")
    for kind, op, _, text, _ in alive:
        print(f"   вижив: {kind} {op}: {text}")


base0, rows0 = analyse(CT, OCL)
show("Версія 5 (відтворення результату книги)", base0, rows0)

# ---------------- завдання 2
folder = HERE / "clock"
folder.mkdir(exist_ok=True)
model = write(folder / "domain_clock.puml", sub(cs.MODEL.read_text(encoding="utf-8"), "@enduml",
                                                "class Система {\n  поточнийЧас : ДатаЧас\n}\n@enduml"))
snapshot = json.loads((P72 / "snapshot_typed.json").read_text(encoding="utf-8"))
snapshot["обʼєкти"]["сис"] = {"клас": "Система", "поточнийЧас": {"значення": "2026-11-28T12:00"}}
write(folder / "snapshot_typed.json", json.dumps(snapshot, ensure_ascii=False, indent=1) + "\n")
scenarios = [shutil.copy(p, folder / p.name) for p in cs.SCEN]
Q6 = ("  post Q6_моментСтворення: result.часСтворення.значення = "
      "Система.allInstances()->any(х | true).поточнийЧас.значення\n")
anchor = "  post Q5_звʼязки: result.клієнт = клієнт and result.продавець = продавець and клієнт.замовлення->includes(result)\n"
ct_clock = write(folder / "contracts_clock.ct", sub(CT.read_text(encoding="utf-8"), anchor, anchor + Q6))
base, rows = analyse(ct_clock, OCL, model=model, scenarios=scenarios)
print("===== Завдання 2")
show("з годинником і Q6", base, rows)
for kind, op, _, text, rules in rows:
    if op == "оформитиЗамовлення" and "черезХв(-120)" in text:
        print(f"   мутант «{text}» → {', '.join(sorted(rules)) or 'ВИЖИВ'}")
print("   змінено: модель +1 клас (1 атрибут); знімок +1 обʼєкт; контрактів 1 (+1 рядок); "
      f"файлів сценаріїв 0 з {len(scenarios)}")

# ---------------- завдання 3
QUERY = """context Замовлення::сплачено() : Real
body: self.платежі->select(п | п.вид = ВидПлатежу::оплата)->collect(п | п.сума.сума)->sum()
    - self.платежі->select(п | п.вид = ВидПлатежу::повернення)->collect(п | п.сума.сума)->sum()

"""
text = OCL.read_text(encoding="utf-8")


def replace_invariant(text, name, body):
    start = text.index(f"inv {name}:")
    ends = [i for i in (text.find(m, start + 5) for m in ("\ninv ", "\ncontext ", "\n--", "\n\n")) if i > 0]
    return text[:start] + f"inv {name}:\n    {body}" + text[min(ends):]


for name, body in (
        ("П1_поверненняНеБільшеОплати", "self.сплачено() >= 0"),
        ("П2_скасованеБезСписання", "self.статус = СтатусЗамовлення::скасовано implies self.сплачено() = 0"),
        ("Ж5_онлайнОплаченоПовністю", "(self.спосібОплати <> СпосібОплати::готівка and self.статус <> "
         "СтатусЗамовлення::створено\n      and self.статус <> СтатусЗамовлення::скасовано)\n"
         "      implies self.сплачено() = self.сумаЗначення"),
        ("Ж6_готівкаПісляВручення", "(self.спосібОплати = СпосібОплати::готівка and self.статус = "
         "СтатусЗамовлення::доставлено)\n      implies self.сплачено() = self.сумаЗначення")):
    text = replace_invariant(text, name, body)
ocl_query = write(HERE / "delivery_v6_query.ocl", sub(text, "context Замовлення::статус", QUERY + "context Замовлення::статус"))
base, rows = analyse(CT, ocl_query)
print("===== Завдання 3")
show("П1, П2, Ж5, Ж6 через сплачено()", base, rows)
before = {(k, o, t): r for k, o, _, t, r in rows0}
after = {(k, o, t): r for k, o, _, t, r in rows}
print(f"   мутантів з іншим вердиктом: {sum(bool(before[k]) != bool(after[k]) for k in before)}; "
      f"з іншим набором правил: {sum(before[k] != after[k] for k in before)}")
for key in before:
    if before[key] != after[key]:
        print(f"   {key}: було {sorted(before[key])}, стало {sorted(after[key])}")

"""Завдання 3.2-6. Крок конвеєра перевірки моделей: документ OCL відповідає моделі.

  python solutions/ch03/3.2/model_ci_ocl.py [<модель предметної області.puml>]
  python solutions/ch03/3.2/model_ci_ocl.py --mutations     — які зміни моделі блокує крок

Крок 6а: Ecore-модель будується з .puml і весь delivery_v2.ocl розбирається за нею.
Крок 6б: інваріанти обчислюються на наборі прикладів з очікуваними результатами.
Код повернення 1 — злиття заблоковано. Крок викликається в конвеєрі після tools/model_ci.py.
"""
import re
import sys
import tempfile
from pathlib import Path

from oclkit import DOMAIN, ТУТ, ocl, order

sys.stdout.reconfigure(encoding="utf-8")
DOC = ТУТ / "delivery_v2.ocl"
EXAMPLES = [  # (замовлення, позиції, {інваріант: очікуваний результат})
    ("добре", [(2, 150, "піца"), (1, 89, "сік")], {"І1": True, "І2": True, "І3": True, "І4": True, "В6": True}),
    ("порожнє", [], {"І1": False, "В6": False}),
    ("нуль", [(0, 150, "піца"), (2, 100, "сік")], {"І2": False, "В6": True}),
    ("мало", [(1, 120, "піца")], {"В6": False}),
    ("межа", [(2, 100, "піца")], {"В6": True}),
    ("дубль", [(1, 150, "піца"), (1, 150, "піца")], {"І4": False}),
    ("відʼємна", [(1, -5, "піца"), (3, 100, "сік")], {"І3": False}),
]


def invariants():
    block = re.search(r"context Замовлення\n(.*?)\ncontext ", DOC.read_text(encoding="utf-8"), re.S).group(1)
    return {m.group(1): " ".join(m.group(3).split())
            for m in re.finditer(r"inv (\w+?)_(\w+):(.*?)(?=\ninv |\Z)", block, re.S)}


def step(puml):
    problems = []
    doc = ocl([("DOC", DOC)], puml)
    for line in doc:
        x = line.split("\t")
        if x[0] == "МОДЕЛЬ: невідомий тип" or line.startswith("МОДЕЛЬ"):
            problems.append(line)
        if x[0] == "DOC" and x[1] != "ok":
            problems.append("6а розбір документа: " + x[3])
    if problems:
        return problems
    inv = invariants()
    script = [("INV", k, "Замовлення", v) for k, v in inv.items()]
    for name, positions, expected in EXAMPLES:
        script += order(name, positions) + [("CHECK", k, name) for k in expected]
    out = [line.split("\t") for line in ocl(script, puml)]
    for x in out:
        if x[0] in ("PARSE", "ERROR") and x[2] == "fail":
            problems.append(f"6б {x[1]}: {x[3]}")
    for name, _p, expected in EXAMPLES:
        for k, value in expected.items():
            got = next((x[3] for x in out if x[:3] == ["CHECK", k, name]), "немає результату")
            if got != str(value).lower():
                problems.append(f"6б приклад «{name}», {k}: {got}, очікувано {str(value).lower()}")
    return problems


MUTATIONS = [  # (опис, шуканий фрагмент domain_v2.puml, заміна)
    ("без змін", "", ""),
    ("перейменовано атрибут кількість → число", "  кількість : Integer", "  число : Integer"),
    ("видалено атрибут Продавець.мінімальнаСума", "  мінімальнаСума : Гроші\n", ""),
    ("тип кількість: Integer → String", "  кількість : Integer", "  кількість : String"),
    ("видалено літерал створено", "<<enumeration>> {\n  створено\n", "<<enumeration>> {\n"),
    ("перейменовано клас Продавець → Постачальник", "Продавець", "Постачальник"),
    ("видалено асоціацію «стосується» (позиція—товар)", 'ПозиціяЗамовлення "0..*" -- "1" Товар : стосується >\n', ""),
    ("кратність позицій 1..* → 0..*", '*-- "1..*" ПозиціяЗамовлення', '*-- "0..*" ПозиціяЗамовлення'),
    ("кратність продавця 1 → 0..1", '"0..*" -- "1" Продавець', '"0..*" -- "0..1" Продавець'),
    ("перейменовано асоціацію «оформлює»", " : оформлює >", " : створює >"),
    ("додано атрибут Замовлення.коментар", "  номер : String\n", "  номер : String\n  коментар : String [0..1]\n"),
]


def mutations():
    base = DOMAIN.read_text(encoding="utf-8")
    print(f"{'Зміна моделі':<52}{'крок OCL':<10}перша причина")
    for label, old, new in MUTATIONS:
        assert old in base, label
        f = Path(tempfile.mkdtemp()) / "domain.puml"
        f.write_text(base.replace(old, new) if old else base, encoding="utf-8")
        problems = step(f)
        print(f"{label:<52}{'БЛОКУЄ' if problems else 'пропускає':<10}{problems[0][:95] if problems else ''}")


if __name__ == "__main__":
    if "--mutations" in sys.argv:
        mutations()
        sys.exit(0)
    model = Path(sys.argv[1]) if len(sys.argv) > 1 else DOMAIN
    problems = step(model)
    print(f"[{'ПОМИЛКА' if problems else 'OK '}] 6. OCL: {DOC.name} ↔ {model.name}; прикладів {len(EXAMPLES)}")
    for p in problems:
        print("      " + p)
    sys.exit(1 if problems else 0)

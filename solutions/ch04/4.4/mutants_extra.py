"""Exercises 4.4-3 and 4.4-5. Three new mutants and a synonym oracle.

FOR UKRAINIAN TEXT: the experiment was run for the Ukrainian text, so the inputs, prompts, rules and output below stay Ukrainian.

Завдання 4.4-3 і 4.4-5. Три нові мутанти, оракул синонімів (М10) і правила для невиявлених.

  python solutions/ch04/4.4/mutants_extra.py

Оракули книги: check_domain_model.py (А1–А5), model_grounding.py (Г1–Г3).
Нові правила:
  Р1 узагальнення без власних ознак: підклас без власних атрибутів і асоціацій, або підклас, чия пара з
     надкласом уже повʼязана асоціацією (узагальнення замість асоціації);
  Р2 «існування частини»: композиція A *-- B, де B має ще асоціацію з кратністю «1» на боці іншого цілого
     і згадується в текстах незалежно від A, — привід перевірити життєвий цикл (сигнал, а не помилка);
  Р3 дві й більше асоціацій між тією самою парою класів — перевірити, чи це різні ролі;
  Г4 синоніми глосарія: назва класу збігається із синонімом терміна, а не з самим терміном.
"""
import csv
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from check_domain_model import check, parse  # noqa: E402

P43 = ROOT / "chapters/ch04/code/p43-uk"
GOLD = ROOT / "chapters/ch02/code/frozen-uk/domain_v2.puml"
GLOSSARY = ROOT / "chapters/ch05/glossary_delivery_platform_uk.csv"
TEXTS = [P43 / "requirements_v4.json", P43 / "uc_specs_v2.md", P43 / "stories_v2.feature"]
OUT = HERE / "mutants"
OUT.mkdir(exist_ok=True)


def grounding(path):
    g = subprocess.run([sys.executable, str(ROOT / "tools/model_grounding_uk.py"), str(path), *map(str, TEXTS),
                        "--glossary", str(GLOSSARY)], capture_output=True, encoding="utf-8").stdout
    return tuple(map(int, re.search(r"Г1 — (\d+), Г2 — (\d+), Г3 — (\d+)", g).groups()))


def raw_links(path):
    """Усі звʼязки з тексту: (лівий, кратність, стрілка, кратність, правий)."""
    rx = re.compile(r'^\s*([^\s"\']+)\s+(?:"([^"]*)"\s+)?([<*o|]*[-.]+[*o|>]*)\s+(?:"([^"]*)"\s+)?([^\s":]+)')
    return [m.groups() for line in path.read_text(encoding="utf-8").splitlines() if (m := rx.match(line))
            and "[hidden]" not in line]


def rule_generalization(path):
    classes, _k, members, assocs = parse(path)
    found = []
    for left, _m1, arrow, _m2, right in raw_links(path):
        if "<|" in arrow or "|>" in arrow:
            parent, child = (left, right) if arrow.startswith("<|") else (right, left)
            own_attr = bool(members.get(child))
            own_assoc = any(child in (a[0], a[4]) and "|" not in a[2] for a in assocs)
            if not own_attr and not own_assoc:
                found.append(f"Р1 «{child}» — підклас «{parent}» без власних атрибутів і асоціацій")
            elif not own_attr:
                found.append(f"Р1 «{child}» — підклас «{parent}» без власних атрибутів (є лише асоціації)")
    return found


def rule_new_composition(path, baseline):
    now = {(a, b) for a, _1, arrow, _2, b in raw_links(path) if arrow.startswith("*")}
    base = {(a, b) for a, _1, arrow, _2, b in raw_links(baseline) if arrow.startswith("*")}
    return [f"Р2 нова композиція {a} *-- {b}: підтвердьте, що {b} не існує без {a}" for a, b in sorted(now - base)]


def rule_double(path):
    c = Counter(frozenset((a, b)) for a, _1, arrow, _2, b in raw_links(path) if "|" not in arrow)
    return [f"Р3 між {' і '.join(sorted(p))} асоціацій: {n}" for p, n in c.items() if n > 1]


def rule_synonyms(path):
    rows = list(csv.DictReader(GLOSSARY.open(encoding="utf-8"), delimiter=";"))
    terms = {r["термін"].lower() for r in rows}
    norm = lambda s: s.lower().replace("'", "ʼ").strip()
    synonyms = {}
    for r in rows:
        for s in (r["синоніми"] or "").split(","):
            if norm(s) and norm(s) not in {norm(t) for t in terms}:
                synonyms.setdefault(norm(s), []).append(f"{r['термін']} ({r['контекст']})")
    classes, *_ = parse(path)
    return [f"Г4 клас «{c}» — синонім терміна {', '.join(synonyms[norm(c)])}" for c in classes if norm(c) in synonyms]


def requirement_stems():
    data = json.loads(TEXTS[0].read_text(encoding="utf-8"))
    text = " ".join(r["текст"] for r in data["вимоги_зацікавлених_сторін"] + data["системні_вимоги"])
    return {w[:4] for w in re.findall(r"[а-яіїєґʼ]+", text.lower())}


def rule_synonyms_refined(path):
    """Г4у: синонім глосарія, якого самі вимоги не вживають (інакше це термін іншого контексту)."""
    used = requirement_stems()
    return [x.replace("Г4", "Г4у", 1) for x in rule_synonyms(path)
            if re.search(r"клас «(.+?)»", x).group(1).lower()[:4] not in used]


def swap(text, old, new):
    assert old in text, old
    return text.replace(old, new, 1)


src = GOLD.read_text(encoding="utf-8")
MUTANTS = [
    ("М11", "хибне узагальнення Курʼєр --|> Клієнт",
     lambda t: swap(t, "@enduml", "Клієнт <|-- Курʼєр\n@enduml")),
    ("М12", "композиція замість асоціації Клієнт *-- Замовлення",
     lambda t: swap(t, 'Клієнт "1" -- "0..*" Замовлення', 'Клієнт "1" *-- "0..*" Замовлення')),
    ("М13", "подвійна асоціація Замовлення — Продавець",
     lambda t: swap(t, "@enduml", 'Замовлення "0..*" -- "1" Продавець : виконує\n@enduml')),
    ("М10", "синонім замість терміна: Водій замість Курʼєр", lambda t: t.replace("Курʼєр", "Водій")),
]

base_a, base_g = len(check(GOLD)[2]), grounding(GOLD)
rules = {"Р1": rule_generalization, "Р2": lambda p: rule_new_composition(p, GOLD), "Р3": rule_double, "Г4": rule_synonyms, "Г4у": rule_synonyms_refined}
print(f"Еталон: А1–А5 — {base_a}; Г1/Г2/Г3 — {base_g}; спрацювань нових правил на еталоні: "
      + str({k: len(f(GOLD)) for k, f in rules.items()}))
for code, title, mutate in MUTANTS:
    p = OUT / f"{code}.puml"
    p.write_text(mutate(src), encoding="utf-8", newline="\n")
    a, g = len(check(p)[2]), grounding(p)
    book = []
    if a > base_a:
        book.append("структура")
    if g[0] > base_g[0] or g[1] > base_g[1]:
        book.append("обґрунтованість")
    if g[2] > base_g[2]:
        book.append("пропуск звʼязку")
    new = [x for f in rules.values() for x in f(p)]
    print(f"{code} {title}\n   оракули книги: {', '.join(book) or 'НЕ ВИЯВИЛИ'} (А={a}, Г={g})")
    for x in new:
        print("   " + x)
    if not new:
        print("   нові правила: не спрацювали")

print("Г4 на інших моделях кейсу:")
for p in (ROOT / "chapters/ch05/code/p51-uk/domain_v3.puml", ROOT / "chapters/ch05/code/p54-uk/domain_v4.puml",
          ROOT / "chapters/ch02/code/frozen-uk/platform.uml"):
    if p.suffix == ".puml" and p.exists():
        print(f"   {p.name}: Г4 — {len(rule_synonyms(p))}, Г4у — {len(rule_synonyms_refined(p))}")

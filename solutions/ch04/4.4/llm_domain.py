"""Exercise 4.4-1. A domain model from an LLM with a repair loop driven by oracles.

FOR UKRAINIAN TEXT: the experiment was run for the Ukrainian text, so the inputs, prompts, rules and output below stay Ukrainian.

Завдання 4.4-1. Модель предметної області від LLM за лістингом 4.14 з циклом ремонту за оракулами.

  python solutions/ch04/4.4/llm_domain.py     — 3 прогони, до 3 ітерацій ремонту (кеш у runs/)

Оракули: tools/check_domain_model.py (А1–А5) і tools/model_grounding.py (Г1–Г3, з глосарієм).
Ремонт зупиняється, коли А1–А5 і Г1 не мають зауважень і Г2, Г3 не гірші, ніж в еталона.
Наприкінці модель порівнюється з domain_v2.puml за типами помилок табл. 4.40.
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools/frozen-uk"))
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
import json  # noqa: E402

from check_domain_model import check, parse  # noqa: E402
from llm import ask, code_block  # noqa: E402
from model_diff import ATTR_RE, bounds  # noqa: E402

P43 = ROOT / "chapters/ch04/code/p43-uk"
GOLD = ROOT / "chapters/ch02/code/frozen-uk/domain_v2.puml"
GLOSSARY = ROOT / "chapters/ch05/glossary_delivery_platform_uk.csv"
TEXTS = [P43 / "requirements_v4.json", P43 / "uc_specs_v2.md", P43 / "stories_v2.feature"]
req = json.loads(TEXTS[0].read_text(encoding="utf-8"))

BASE = f"""РОЛЬ: Ти — аналітик, що будує модель предметної області (рівень аналізу, UML 2.5.1) для платформи доставки їжі.
ВХІД:
1. Глосарій (терміни є обовʼязковими назвами класів; синоніми заборонені):
{GLOSSARY.read_text(encoding='utf-8')}
2. Системні вимоги з ідентифікаторами:
{chr(10).join(r['id'] + ': ' + r['текст'] for r in req['системні_вимоги'])}
3. Специфікації прецедентів (кроки з подіями у {{}}):
{TEXTS[1].read_text(encoding='utf-8')}
ЗАВДАННЯ (виконуй підзадачами):
А. Перелічи класи. Для кожного вкажи вимоги, що його обґрунтовують (коментарем PlantUML з апострофом).
Б. Для кожного класу перелічи атрибути з типами з набору {{Integer, String, Boolean, Real, Гроші, Адреса, ДатаЧас}}.
В. Перелічи асоціації з назвами і кратностями на обох кінцях; композицію — лише для частин цілого.
ОБМЕЖЕННЯ:
- без операцій, видимості, навігованості і зовнішніх ключів (…Id);
- тип атрибута не може бути класом моделі — використовуй асоціацію;
- типи Гроші, Адреса, ДатаЧас оголоси як class з позначкою <<dataType>>;
- не вигадуй класів, яких немає в глосарії і вимогах.
ФОРМАТ ВИХОДУ: лише код PlantUML між @startuml і @enduml; асоціації у вигляді
Клас1 "1" -- "0..*" Клас2 : назва"""


def oracles(path):
    a = subprocess.run([sys.executable, str(ROOT / "tools/frozen-uk/check_domain_model.py"), str(path)], capture_output=True,
                       encoding="utf-8").stdout
    g = subprocess.run([sys.executable, str(ROOT / "tools/model_grounding_uk.py"), str(path), *map(str, TEXTS),
                        "--glossary", str(GLOSSARY)], capture_output=True, encoding="utf-8").stdout
    structural = len(check(path)[2])
    m = re.search(r"Г1 — (\d+), Г2 — (\d+), Г3 — (\d+)", g)
    return structural, tuple(map(int, m.groups())), a, g


def generate(seed):
    previous, history = None, []
    for iteration in range(4):
        prompt = BASE
        if previous:
            prompt += ("\n\nПОПЕРЕДНЯ ВЕРСІЯ:\n" + previous[0] + "\nЗВОРОТНИЙ ЗВʼЯЗОК: зауваження оракулів:\n"
                       + previous[1] + "\nВиправ лише зазначені елементи, решту залиш без змін.")
        rec = ask(HERE, f"domain_s{seed}_i{iteration}", prompt, seed=seed, temperature=0.3)
        path = HERE / "runs" / f"domain_s{seed}_i{iteration}.puml"
        path.write_text(code_block(rec["content"]), encoding="utf-8", newline="\n")
        structural, ground, a_out, g_out = oracles(path)
        history.append((iteration, structural, ground, len(parse(path)[0]), len(parse(path)[1])))
        if structural == 0 and ground[0] == 0 and ground[1] <= 3 and ground[2] <= 4 and len(parse(path)[0]) > 0:
            break
        previous = (path.read_text(encoding="utf-8"), a_out.split("\n", 2)[-1] + "\n" + g_out.split("\n", 1)[-1])
    return path, history


def shape(path):
    classes, kinds, members, assocs = parse(path)
    domain = {c for c in classes if kinds[c] not in ("enum", "dataType", "enumeration")}
    attrs = set()
    for c in domain:
        for m in members[c]:
            a = ATTR_RE.match(m.lstrip("+-#~ "))
            if a:
                attrs.add((c, a.group(2)))
    links = {}
    for left, m1, _arrow, m2, right, _n in assocs:
        links[frozenset((left, right))] = {left: bounds(m1 or "1"), right: bounds(m2 or "1")}
    return domain, attrs, links


def compare(path):
    gc, ga, gl = shape(GOLD)
    mc, ma, ml = shape(path)
    wrong = [p for p in set(gl) & set(ml) if gl[p] != ml[p]]
    problems = check(path)[2]
    names = lambda pairs: "; ".join(sorted("—".join(sorted(p)) for p in pairs)) or "немає"
    print(f"   класи: збіг {len(gc & mc)} з {len(gc)}; пропущено (ПВ2): {', '.join(sorted(gc - mc)) or 'немає'}; "
          f"зайві (ПВ1/ПВ9): {', '.join(sorted(mc - gc)) or 'немає'}")
    print(f"   атрибути класів: збіг {len(ga & ma)} з {len(ga)}; зайвих {len(ma - ga)}")
    print(f"   асоціації за парами класів: збіг {len(set(gl) & set(ml))} з {len(gl)}")
    print(f"      пропущені (ПВ3): {names(set(gl) - set(ml))}")
    print(f"      зайві (ПВ3): {names(set(ml) - set(gl))}")
    print(f"   хибна кратність серед спільних пар (ПВ4): {len(wrong)}: {names(wrong)}")
    print(f"   структурні порушення (ПВ5–ПВ7): {len(problems)}"
          + "".join(f"\n      [{c}] {t}" for c, t in problems[:6]))


if __name__ == "__main__":
    for seed in (1, 2, 3):
        path, history = generate(seed)
        print(f"== прогін {seed}")
        for iteration, structural, ground, n, na in history:
            print(f"   ітерація {iteration}: класифікаторів {n}, асоціацій {na}; А1–А5: {structural}; "
                  f"Г1/Г2/Г3: {ground[0]}/{ground[1]}/{ground[2]}")
        compare(path)

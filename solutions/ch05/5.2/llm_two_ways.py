"""Exercise 5.2-4. A model from a description: a single prompt versus a staged template.

FOR UKRAINIAN TEXT: the experiment was run for a Ukrainian description, so the inputs, matching rules and output stay Ukrainian.

Завдання 5.2-4. Модель за описом п. 5.2.4: одним запитом і за поетапним шаблоном лістингу 5.7.

  python solutions/ch05/5.2/llm_two_ways.py     — по 3 прогони на спосіб (кеш у runs/)

Обидва способи отримують однаковий вхід — лише текстовий опис (глосарій не додається, бо він уже містить
назви класів еталона). Еталон — рис. 5.7. Зіставлення за назвами без урахування апострофів і регістру;
атрибут — пара (клас, назва); асоціація — невпорядкована пара класів. Класи типів і переліки не враховуються.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(ROOT / "tools/frozen-uk"))
from check_domain_model import check, parse  # noqa: E402
from llm import ask, code_block  # noqa: E402
from model_diff import ATTR_RE  # noqa: E402

GOLD = HERE / "frozen-uk/fig5_1_domain_model.puml"
text = "".join(p.read_text(encoding="utf-8") for p in sorted((ROOT.parent / "manuscript/lambert_v2/ch05").glob("part*.md"))) \
    if (ROOT.parent / "manuscript").exists() else ""
DESCRIPTION_FILE = HERE / "description.txt"
if not DESCRIPTION_FILE.exists():
    quote = next(line for line in text.splitlines() if line.startswith("> Клієнт у мобільному застосунку"))
    DESCRIPTION_FILE.write_text(quote[2:] + "\n", encoding="utf-8", newline="\n")
DESCRIPTION = DESCRIPTION_FILE.read_text(encoding="utf-8").strip()

COMMON = "Результат — діаграма класів PlantUML; асоціації у вигляді Клас1 \"1\" -- \"0..*\" Клас2 : назва >. " \
         "Відповідь — лише код в одному блоці ```."
SINGLE = f"Побудуй модель предметної області (UML 2.5.1, рівень аналізу) за описом.\n{COMMON}\n\nОпис:\n{DESCRIPTION}"
STEP1 = f"""Роль: ти — аналітик, що будує модель предметної області UML 2.5.1 (рівень аналізу).
Сценарії: {DESCRIPTION}
Завдання: назви лише концептуальні класи (не більше 10).
Обмеження: назви лише з тексту; жодних екранів, баз даних, сервісів; для кожного класу вкажи речення, з якого він випливає."""
STEP2 = """Для погоджених класів додай атрибути.
Обмеження: типи Integer, String, Boolean, Real або оголошені «dataType»; закриті набори значень — «enumeration»,
не String і не підкласи; без операцій, видимості та атрибутів із суфіксом Id; похідні атрибути познач символом /."""
STEP3 = """Визнач асоціації між класами та поверни повну модель у PlantUML.
Обмеження: кожна асоціація має назву-дієслово з > або <, кратності на обох кінцях; для кожної кратності з нижньою
межею 0 назви сценарій; композиція (*--) лише за спільного життєвого циклу; без стрілок навігованості.
""" + COMMON


def staged(seed):
    history = ""
    for i, step in enumerate((STEP1, STEP2, STEP3), 1):
        prompt = step if i == 1 else f"Попередні результати:\n{history}\n\nОпис:\n{DESCRIPTION}\n\n{step}"
        rec = ask(HERE, f"staged_s{seed}_step{i}", prompt, seed=seed, temperature=0.3)
        history += f"\n--- Запит {i} ---\n{rec['content']}\n"
    final = code_block(rec["content"])
    path = HERE / "runs" / f"staged_s{seed}.puml"
    path.write_text(final, encoding="utf-8", newline="\n")
    problems = check(path)[2]
    if problems:   # запит 3′ — виправлення за звітом валідатора
        report = "\n".join(f"[{c}] {t}" for c, t in problems)
        rec = ask(HERE, f"staged_s{seed}_fix", f"Модель:\n{final}\nВалідатор повернув порушення:\n{report}\n"
                  f"Виправ лише зазначені елементи; решту моделі не змінюй.\n{COMMON}", seed=seed, temperature=0.3)
        path.write_text(code_block(rec["content"]), encoding="utf-8", newline="\n")
    return path, len(problems)


def single(seed):
    rec = ask(HERE, f"single_s{seed}", SINGLE, seed=seed, temperature=0.3)
    path = HERE / "runs" / f"single_s{seed}.puml"
    path.write_text(code_block(rec["content"]), encoding="utf-8", newline="\n")
    return path, None


norm = lambda s: s.lower().replace("'", "").replace("ʼ", "").replace("’", "")


def elements(path):
    classes, kinds, members, assocs = parse(path)
    domain = {c for c in classes if kinds[c] not in ("enum", "enumeration", "dataType")}
    cls = {norm(c) for c in domain}
    attrs = {(norm(c), norm(a.group(2))) for c in domain for m in members[c]
             if (a := ATTR_RE.match(m.lstrip("+-#~ ")))}
    links = {frozenset((norm(a[0]), norm(a[4]))) for a in assocs if a[0] in domain and a[4] in domain}
    return cls, attrs, links


def prf(found, gold):
    tp = len(found & gold)
    p, r = tp / len(found) if found else 0, tp / len(gold) if gold else 0
    return p, r, 2 * p * r / (p + r) if p + r else 0


if __name__ == "__main__":
    gold = elements(GOLD)
    print(f"Еталон: класів {len(gold[0])}, атрибутів {len(gold[1])}, асоціацій {len(gold[2])}")
    print(f"{'прогін':<12}" + "".join(f"{k + ' P/R/F1':<22}" for k in ("класи", "атрибути", "асоціації")) + "А1–А5")
    for title, fn in (("одним", single), ("поетапно", staged)):
        sums = [0, 0, 0]
        for seed in (1, 2, 3):
            path, before = fn(seed)
            cells = [prf(f, g) for f, g in zip(elements(path), gold)]
            sums = [s + c[2] for s, c in zip(sums, cells)]
            note = "" if before is None else f" (до виправлення {before})"
            print(f"{title + ' ' + str(seed):<12}" + "".join(f"{f'{p:.2f}/{r:.2f}/{f:.2f}':<22}" for p, r, f in cells)
                  + f"{len(check(path)[2])}{note}")
        print(f"{title + ' середнє F1':<12} " + "; ".join(f"{s / 3:.2f}" for s in sums))

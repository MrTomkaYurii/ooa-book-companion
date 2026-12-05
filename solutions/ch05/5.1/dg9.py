"""Exercise 5.1-6. GR9 candidates without the function words of the templates.

FOR UKRAINIAN TEXT: the experiment analyses a Ukrainian glossary and Ukrainian project texts, so inputs, rules and output stay Ukrainian.

Завдання 5.1-6. Кандидати ДГ9 без службових слів шаблонів.

  python solutions/ch05/5.1/dg9.py

Замість ручного стоп-списку перед підрахунком з текстів вилучається РОЗМІТКА шаблонів: назви розділів
специфікації, службові фрази завершення розширень, ключові слова історій і Gherkin. Для оцінки є
природна «правильна відповідь»: кандидат для глосарію v1 корисний, якщо відповідне слово стало
терміном (або частиною терміна) у книжковому глосарії v2.
"""
import csv
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from glossary_check_uk import stems_of  # noqa: E402

P43, P51 = ROOT / "chapters/ch04/code/p43-uk", ROOT / "chapters/ch05/code/p51-uk"
BOILERPLATE = [
    r"^(Рівень|Основний актор|Зацікавлені сторони та інтереси|Передумови|Мінімальні гарантії|Гарантії успіху|"
    r"Тригер|Основний сценарій|Розширення|Вимоги):",
    r"ціль користувача|підфункція",
    r"Сценарій (повертається до кроку \d+|завершується (успіхом|невдачею))",
    r"^\s*(Функціонал|Прецедент|Сценарій):",
    r"\bвимоги:|я хочу,?|, щоб\b",
    r"^\s*(Дано|Коли|Тоді|І виконано дію|І)\b",
    r"^\s*#.*$",
]


def clean(path):
    text = Path(path).read_text(encoding="utf-8")
    for rx in BOILERPLATE:
        text = re.sub(rx, " ", text, flags=re.M)
    out = Path(tempfile.mkdtemp()) / Path(path).name
    out.write_text(text, encoding="utf-8")
    return out


def candidates(glossary, texts):
    r = subprocess.run([sys.executable, str(ROOT / "tools/glossary_check_uk.py"), str(glossary),
                        str(P43 / "requirements_v4.json"), *map(str, texts), "--models",
                        str(P51 / "domain_v3.puml"), str(P43 / "order_states_v4.puml")],
                       capture_output=True, encoding="utf-8")
    line = next(x for x in r.stdout.splitlines() if "ДГ9" in x)
    return [(a, int(b)) for a, b in re.findall(r"([\wʼ']+)… \((\d+)\)", line)]


def terms(path):
    return {r["термін"] for r in csv.DictReader(path.open(encoding="utf-8"), delimiter=";")}


v1, v2 = terms(P51 / "glossary_v1.csv"), terms(P51 / "glossary_v2.csv")
new_stems = {s[:4] for t in v2 - v1 for s in stems_of(t)}
raw = [P43 / "uc_specs_v2.md", P43 / "stories_v2.feature"]
cleaned = [clean(x) for x in raw]
print(f"Термінів, доданих у v2: {len(v2 - v1)}")
for version in ("v1", "v2"):
    print(f"== глосарій {version}")
    for label, texts in (("оригінал", raw), ("без розмітки шаблонів", cleaned)):
        c = candidates(P51 / f"glossary_{version}.csv", texts)
        line = ", ".join(f"{s}… ({n}){'*' if version == 'v1' and s[:4] in new_stems else ''}" for s, n in c)
        print(f"   {label:<24}кандидатів {len(c):>2}: {line}")
        if version == "v1":
            good = [s for s, _ in c if s[:4] in new_stems]
            print(f"   {'':<24}корисних (*, стали термінами v2): {len(good)} з {len(c)} "
                  f"({100 * len(good) / max(len(c), 1):.0f} %)")

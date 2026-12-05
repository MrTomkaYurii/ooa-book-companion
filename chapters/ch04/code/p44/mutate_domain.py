"""Підрозділ 4.4. Мутаційна оцінка «оракулів» для згенерованих моделей предметної області.

  python chapters/ch04/code/p44/mutate_domain.py

У канонічну модель v2 (chapters/ch02/code/frozen-uk/domain_v2.puml) по черзі вносяться типові помилки, які
дослідження 2023–2026 рр. фіксують у моделях, згенерованих LLM (вигадані елементи, зовнішні ключі, операції
в моделі аналізу, пропущені зв'язки, хибні кратності, синоніми замість термінів). Для кожного мутанта запускаються
структурна перевірка tools/check_domain_model.py (А1–А5, підрозділ 5.2) і перевірка обґрунтованості
tools/model_grounding.py (Г1–Г3); мутант вважається виявленим, якщо кількість зауважень зросла порівняно з еталоном.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SRC = ROOT / "chapters/ch02/code/frozen-uk/domain_v2.puml"
OUT = Path(__file__).resolve().parent / "mutants"
P43 = ROOT / "chapters/ch04/code/p43-uk"
TEXTS = [str(P43 / "requirements_v4.json"), str(P43 / "uc_specs_v2.md"), str(P43 / "stories_v2.feature"),
         "--glossary", str(ROOT / "chapters/ch05/glossary_delivery_platform.csv")]


def add_member(t, cls, member):
    return re.sub(r"(class " + cls + r" \{\n)", r"\1  " + member + "\n", t, count=1)


MUT = [
    ("М1", "вигаданий клас ПрограмаЛояльності з асоціацією",
     lambda t: t.replace("@enduml", 'class ПрограмаЛояльності {\n  бали : Integer\n}\n'
                         'Клієнт "1" -- "0..1" ПрограмаЛояльності : бере участь >\n@enduml')),
    ("М2", "вигаданий атрибут Курʼєр.рейтинг", lambda t: add_member(t, "Курʼєр", "рейтинг : Real")),
    ("М3", "зовнішній ключ Замовлення.клієнтId", lambda t: add_member(t, "Замовлення", "клієнтId : Integer")),
    ("М4", "атрибут з типом-класом Замовлення.клієнт : Клієнт", lambda t: add_member(t, "Замовлення", "клієнт : Клієнт")),
    ("М5", "операція в моделі аналізу Замовлення.оформити()", lambda t: add_member(t, "Замовлення", "+оформити()")),
    ("М6", "пропущена асоціація Замовлення — Платіж",
     lambda t: t.replace('Замовлення "1" -- "0..*" Платіж : оплачується >\n', "")),
    ("М7", "хибна кратність позицій 0..* замість 1..*",
     lambda t: t.replace('Замовлення "1" *-- "1..*" ПозиціяЗамовлення', 'Замовлення "1" *-- "0..*" ПозиціяЗамовлення')),
    ("М8", "кратність композита 1..* (Продавець — Товар)",
     lambda t: t.replace('Продавець "1" *-- "0..*" Товар', 'Продавець "1..*" *-- "0..*" Товар')),
    ("М9", "асоціація без назви (Замовлення — Доставка)",
     lambda t: t.replace('Доставка : доставляється >', 'Доставка')),
    ("М10", "синонім замість терміна: клас Водій замість Курʼєр", lambda t: t.replace("Курʼєр", "Водій")),
]


def counts(path):
    a = subprocess.run([sys.executable, str(ROOT / "tools/check_domain_model.py"), str(path)],
                       capture_output=True, text=True, encoding="utf-8")
    na = len(re.findall(r"^\s*\[?A\d", a.stdout, re.M)) or (0 if "No violations" in a.stdout else
                                                          len([l for l in a.stdout.splitlines() if "A" in l[:8]]))
    g = subprocess.run([sys.executable, str(ROOT / "tools/model_grounding.py"), str(path)] + TEXTS,
                       capture_output=True, text=True, encoding="utf-8")
    m = re.search(r"Г1 — (\d+), Г2 — (\d+), Г3 — (\d+)", g.stdout)
    return na, tuple(int(x) for x in m.groups()), a.stdout


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(exist_ok=True)
    base_a, base_g, _ = counts(SRC)
    print(f"Еталон domain_v2.puml: А1–А5 — {base_a}; Г1/Г2/Г3 — {base_g}")
    print(f"{'мутант':<5} {'помилка':<52} {'А1–А5':>6} {'Г1':>3} {'Г2':>3} {'Г3':>3}  виявлено")
    src = SRC.read_text(encoding="utf-8")
    found = 0
    for code, name, f in MUT:
        t = f(src)
        assert t != src, code
        p = OUT / f"{code}.puml"
        p.write_text(t, encoding="utf-8")
        na, g, out = counts(p)
        by = []
        if na > base_a:
            by.append("структура")
        if g[0] > base_g[0] or g[1] > base_g[1]:
            by.append("обґрунтованість")
        if g[2] > base_g[2]:
            by.append("пропуск зв'язку")
        found += bool(by)
        print(f"{code:<5} {name:<52} {na:>6} {g[0]:>3} {g[1]:>3} {g[2]:>3}  {', '.join(by) or 'НІ'}")
    print(f"Виявлено мутантів: {found} з {len(MUT)}")


if __name__ == "__main__":
    main()

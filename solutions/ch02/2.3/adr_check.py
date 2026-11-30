"""Завдання 2.3-6. Перевірка зв’язку «запис рішення (ADR) ↔ елементи моделі» в обидва боки.

  python solutions/ch02/2.3/adr_check.py <тека проєкту>        (ADR у <тека>/adr/*.md, моделі — у <тека>/models)

Напрям ADR → модель: рядок «Елементи:» запису перелічує елементи через кому; кожен має існувати:
  Клас                         — класифікатор будь-якої моделі класів у models/;
  Клас.атрибут                 — атрибут (або літерал переліку) цього класифікатора;
  стан --подія--> стан         — перехід будь-якого автомата станів у models/;
  стан                         — стан будь-якого автомата;
  models/файл.puml             — файл моделі.
Напрям модель → ADR: коментар PlantUML «' ADR-NNNN…» у файлі моделі має вказувати на наявний запис adr/NNNN-*.md,
і цей запис має згадувати файл моделі в «Елементи:».
Обов’язкові розділи запису (шаблон М. Найгарда): Статус, Контекст, Рішення, Наслідки.
Код повернення 1 — є порушення (придатно для конвеєра CI).
"""
import re
import sys
from pathlib import Path

КОРІНЬ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(КОРІНЬ / "tools"))
from model_ci import puml_transitions  # noqa: E402
from model_diff import model  # noqa: E402

TRANS = re.compile(r"^(\S+)\s+--(\S+)-->\s+(\S+)$")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    root = Path(sys.argv[1])
    класи, члени, переходи, стани = set(), set(), set(), set()
    for f in sorted((root / "models").glob("*.puml")):
        t = f.read_text(encoding="utf-8")
        if re.search(r"^\s*(\[\*\]|\S+)\s+-+>\s+\S+\s*:", t, re.M) and "[*]" in t:
            tr = puml_transitions(f)
            переходи |= tr
            стани |= {s for s, _, _ in tr} | {d for _, _, d in tr}
        else:
            kinds, attrs, literals, _ = model(f)
            класи |= set(kinds)
            члени |= {f"{c}.{a.lstrip('/')}" for c, a in attrs} | {f"{c}.{l}" for c, ls in literals.items() for l in ls}
    порушення = 0
    записи = {}
    for adr in sorted((root / "adr").glob("[0-9][0-9][0-9][0-9]-*.md")):
        t = adr.read_text(encoding="utf-8")
        nnnn = adr.name[:4]
        m = re.search(r"^Елементи:\s*(.+)$", t, re.M)
        refs = [x.strip() for x in m.group(1).split(",")] if m else []
        записи[nnnn] = refs
        print(f"ADR-{nnnn} ({adr.name})")
        for розділ in ("Статус:", "## Контекст", "## Рішення", "## Наслідки"):
            if розділ not in t:
                порушення += 1
                print(f"  [ПОРУШЕННЯ] немає розділу «{розділ.strip('#: ')}»")
        if not refs:
            порушення += 1
            print("  [ПОРУШЕННЯ] немає рядка «Елементи:» — рішення не прив’язане до моделі")
        for r in refs:
            if r.startswith("models/"):
                ok, що = (root / r).exists(), "файл моделі"
            elif (tm := TRANS.match(r)):
                ok, що = (tm.group(1), tm.group(2), tm.group(3)) in переходи, "перехід автомата"
            elif "." in r:
                ok, що = r in члени, "атрибут/літерал"
            else:
                ok, що = r in класи or r in стани, "класифікатор/стан"
            порушення += not ok
            print(f"  [{'OK' if ok else 'НЕМАЄ'}] {що}: {r}")
    for f in sorted((root / "models").glob("*.puml")):
        for nnnn in re.findall(r"^\s*'\s*ADR-(\d{4})", f.read_text(encoding="utf-8"), re.M):
            rel = f"models/{f.name}"
            if nnnn not in записи:
                порушення += 1
                print(f"[ПОРУШЕННЯ] {rel} посилається на ADR-{nnnn}, якого немає в adr/")
            elif rel not in записи[nnnn]:
                порушення += 1
                print(f"[ПОРУШЕННЯ] {rel} посилається на ADR-{nnnn}, але запис не згадує цей файл у «Елементи:»")
            else:
                print(f"[OK] {rel} → ADR-{nnnn} і назад")
    print(f"Порушень: {порушення}")
    return 1 if порушення else 0


if __name__ == "__main__":
    sys.exit(main())

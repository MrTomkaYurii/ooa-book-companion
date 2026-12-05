"""Завдання 4.1-4. Розширення словника нечітких термінів req_check.py і перевірка хибних спрацьовувань.

  python solutions/ch04/4.1/vague_ext.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from req_check_uk import VAGUE  # noqa: E402

NEW = {  # основа: (регулярний вираз, приклад дефектної вимоги)
    "надійн": (r"надійн\w*", "Система повинна надійно зберігати замовлення."),
    "якісн": (r"якісн\w*", "Система повинна забезпечувати якісний пошук товарів."),
    "легк": (r"легк\w*|легко", "Система повинна дозволяти продавцю легко змінювати меню."),
    "зрозуміл": (r"зрозуміл\w*", "Система повинна показувати зрозумілі повідомлення про помилки."),
    "прийнятн": (r"прийнятн\w*", "Система повинна відповідати за прийнятний час."),
}
REJECTED = {"мінімальн": r"мінімальн\w*", "доступн": r"доступн\w*"}
SUITES = ["chapters/ch04/code/frozen-uk/requirements_v2.json", "chapters/ch04/code/p42-uk/requirements_v3.json",
          "chapters/ch04/code/p43-uk/requirements_v4.json", "solutions/ch04/4.1/library/requirements_v2.json"]


def hits(rx, suite):
    data = json.loads((ROOT / suite).read_text(encoding="utf-8"))
    return [(r["id"], m) for r in data["системні_вимоги"]
            for m in re.findall(r"(?<![\w])(?:" + rx + r")", r["текст"].lower())]


old = "|".join(VAGUE.values())
print("1. Нові основи: чи бачить їх словник книги і чи бачить розширений")
for stem, (rx, sample) in NEW.items():
    low = sample.lower()
    print(f"   {stem:<10} книга: {'так' if re.search(old, low) else 'ні ':<4} розширений: "
          f"{'так' if re.search(rx, low) else 'ні'}   «{sample}»")
print("2. Хибні спрацьовування нових основ на чистих наборах")
for suite in SUITES:
    found = [h for rx, _ in NEW.values() for h in hits(rx, suite)]
    print(f"   {suite}: {len(found)} {found or ''}")
print("3. Відхилені кандидати (спрацьовують на правильних вимогах)")
for stem, rx in REJECTED.items():
    found = hits(rx, SUITES[0])
    print(f"   {stem:<10} спрацьовувань на requirements_v2: {len(found)}: "
          + "; ".join(f"{i} «{w}»" for i, w in found[:5]))

"""Завдання 5.4-3. Передумови UC2 *а і US-04 стосуються лише онлайн-оплати; регресія для обох значень.

  python solutions/ch05/5.4/preconditions.py

spec_check.py не має передумов за значеннями атрибутів, тому передумову записано в самому тексті
(«онлайн-оплата»), а цей скрипт перед запуском засобу ВИЛУЧАЄ сценарії, передумова яких для даного
значення спосібОплати не виконується, і повідомляє, скільки їх вилучено. Це обгортка, а не можливість
засобу. Для готівки додано власний критерій: тайм-аут оплати не скасовує замовлення.
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P43, P54 = ROOT / "chapters/ch04/code/p43-uk", ROOT / "chapters/ch05/code/p54-uk"
sys.stdout.reconfigure(encoding="utf-8")
UC = [P43 / "uc_v3_client.puml", P43 / "uc_v3_seller_courier.puml"]


def sub(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


specs = (P54 / "uc_specs_v3.md").read_text(encoding="utf-8")
specs = sub(specs, "*а. Платіж не підтверджено протягом 15 хв після оформлення: {after(15 хв)}",
            "*а. Онлайн-оплата: платіж не підтверджено протягом 15 хв після оформлення: {after(15 хв)}")
stories = (P43 / "stories_v2.feature").read_text(encoding="utf-8")
stories = sub(stories, "  Сценарій: замовлення не оплачено вчасно\n    Дано замовлення в стані «створено»\n",
              "  Сценарій: замовлення не оплачено вчасно\n    Дано замовлення в стані «створено» з онлайн-оплатою\n")
stories = sub(stories, "    І виконано дію «зняттяРезерву»\n",
              "    І виконано дію «зняттяРезерву»\n\n  Сценарій: готівкове замовлення не скасовується за тайм-аутом оплати\n"
              "    Дано замовлення в стані «створено» з оплатою готівкою\n    Коли відбувається подія «after(15 хв)»\n"
              "    Тоді замовлення в стані «створено»\n")
(HERE / "uc_specs_v4.md").write_text(specs, encoding="utf-8", newline="\n")
(HERE / "stories_v3.feature").write_text(stories, encoding="utf-8", newline="\n")


def applicable(text, value):
    dropped = 0
    online, cash = value != "готівка", value == "готівка"
    if not online:
        text, n = re.subn(r"^\*а\. Онлайн-оплата:.*\n(?:^  .*\n)+", "", text, flags=re.M)
        dropped += n
        text, n = re.subn(r"\n  Сценарій:[^\n]*\n    Дано[^\n]*з онлайн-оплатою\n(?:    [^\n]*\n)+", "\n", text)
        dropped += n
    if not cash:
        text, n = re.subn(r"\n  Сценарій:[^\n]*\n    Дано[^\n]*з оплатою готівкою\n(?:    [^\n]*\n)+", "\n", text)
        dropped += n
    return text, dropped


for value in ("картка", "готівка"):
    for kind, name, text in (("uc", "specs.md", specs), ("stories", "stories.feature", stories)):
        filtered, dropped = applicable(text, value)
        f = Path(tempfile.mkdtemp()) / name
        f.write_text(filtered, encoding="utf-8")
        r = subprocess.run([sys.executable, str(ROOT / "tools/spec_check_uk.py"), kind, str(f),
                            str(P54 / "requirements_v5.json"), str(P54 / "order_states_v5.puml"), *map(str, UC),
                            "--var", f"спосібОплати={value}"], capture_output=True, encoding="utf-8")
        lines = [x for x in r.stdout.splitlines() if x.startswith(("Виконання", "Підсумок", "[НІ"))]
        print(f"спосібОплати={value:<8} {kind:<8} не застосовних сценаріїв вилучено: {dropped}; " + "; ".join(lines))
        if "Підсумок: зауважень 0" not in r.stdout:
            print(r.stdout)

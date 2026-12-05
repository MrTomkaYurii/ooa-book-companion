"""Завдання 6.2-1. Специфікації UC6 і UC8 та розширення в SSD; перевірка ssd_check.py.

  python solutions/ch06/6.2/task1.py
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P62 = ROOT / "chapters/ch06/code/p62-uk"
sys.stdout.reconfigure(encoding="utf-8")


def sub(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


UC8 = """
# UC8 Забрати замовлення
Рівень: ціль користувача
Основний актор: Курʼєр
Зацікавлені сторони та інтереси: Курʼєр — не чекати на неготове замовлення і забрати саме своє; Продавець — віддати замовлення лише призначеному курʼєру; Клієнт — отримати їжу гарячою.
Передумови: Замовлення в стані «готово»; курʼєра призначено.
Мінімальні гарантії: Замовлення не передається без звірки коду [СВ-25].
Гарантії успіху: Замовлення в стані «переданоКурʼєру»; клієнта повідомлено.
Тригер: Призначений курʼєр прибуває до закладу.
Основний сценарій:
1. Курʼєр отримує від продавця упаковане замовлення з кодом.
2. Курʼєр передає системі код замовлення (UC11).
3. Система звіряє код з кодом замовлення. [СВ-25]
4. Система переводить замовлення в стан «переданоКурʼєру» {курʼєрЗабрав}
5. Система повідомляє клієнта про передачу замовлення курʼєру. [СВ-22]
Розширення:
1а. Курʼєр прибув раніше, ніж замовлення готове:
  1. Система відкладає підтвердження курʼєра до переходу в стан «готово». [СВ-09]
  2. Сценарій повертається до кроку 2.
3а. Код не збігається:
  1. Система повідомляє курʼєра про невідповідність коду.
  2. Сценарій повертається до кроку 2.
*а. Замовлення скасовано оператором, поки курʼєр не забрав його:
  1. Система повідомляє курʼєра, що замовлення скасовано.
  2. Сценарій завершується невдачею.
Вимоги: СВ-25, СВ-22, СВ-09
"""
uc6 = (ROOT / "solutions/ch04/4.3/uc6.md").read_text(encoding="utf-8")
specs = (ROOT / "chapters/ch05/code/p54-uk/uc_specs_v3.md").read_text(encoding="utf-8").rstrip() + "\n\n" + uc6 + UC8
(HERE / "uc_specs_v4.md").write_text(specs, encoding="utf-8", newline="\n")

s36 = (P62 / "ssd_uc3_6.puml").read_text(encoding="utf-8")
s36 = sub(s36, "Пр -> С : прийнятиЗамовлення(замовлення)\nactivate С\n",
          "break UC6.2а: клієнт уже скасував замовлення\n  Пр -> С : прийнятиЗамовлення(замовлення)\n"
          "  С --> Пр : відмова(замовленняСкасовано)\nend\n"
          "Пр -> С : прийнятиЗамовлення(замовлення)\nactivate С\n")
s36 = sub(s36, "С -> Км : відстаніДоВільнихКурʼєрів(адресаПродавця)\n",
          "opt UC6.4а: вільних курʼєрів немає\n  С ->> Пр : пошукКурʼєраТриває(номер)\nend\n"
          "С -> Км : відстаніДоВільнихКурʼєрів(адресаПродавця)\n")
s78 = (P62 / "ssd_uc7_8.puml").read_text(encoding="utf-8")
s78 = sub(s78, "Кр -> С : забратиЗамовлення(замовлення, курʼєр, код)\nalt код не збігається\n",
          "break UC8.*а: замовлення скасовано оператором до передачі\n  С ->> Кр : замовленняСкасовано(номер)\nend\n"
          "opt UC8.1а: курʼєр прибув раніше готовності — підтвердження відкладено\n"
          "  С ->> Кр : очікуйтеГотовності(номер)\nend\n"
          "Кр -> С : забратиЗамовлення(замовлення, курʼєр, код)\nalt UC8.3а: код не збігається\n")
(HERE / "ssd_uc3_6.puml").write_text(s36, encoding="utf-8", newline="\n")
(HERE / "ssd_uc7_8.puml").write_text(s78, encoding="utf-8", newline="\n")

OTHER = [P62 / f"ssd_uc{x}.puml" for x in ("1", "2", "4", "5")]
SCEN = [P62 / f"с{x}.json" for x in ("1_картка", "2_готівка", "3_мінсума", "4_таймаут", "5_скасування", "6_оператор")]
SCEN += [HERE / "с7_скасування_неоплаченого.json", HERE / "с8_оператор_готово_готівка.json"]


def run(label, spec_file, changed):
    args = [sys.executable, "-I", ROOT / "tools/ssd_check_uk.py", "--model", P62 / "domain_v5.puml", "--sm",
            ROOT / "chapters/ch05/code/p54-uk/order_states_v5.puml", "--ocl", P62 / "delivery_v3.ocl", "--uc",
            ROOT / "chapters/ch04/code/p43-uk/uc_v3_client.puml", ROOT / "chapters/ch04/code/p43-uk/uc_v3_seller_courier.puml",
            "--specs", spec_file, "--contracts", P62 / "contracts_v2.ct", "--ssd", *OTHER, *changed, "--scenario", *SCEN]
    out = subprocess.run([str(a) for a in args], capture_output=True, encoding="utf-8").stdout
    tail = out[out.rindex("Зауваження:"):] if "Зауваження:" in out else "\n".join(out.splitlines()[-3:])
    print(f"== {label}\n{tail.rstrip()}")


run("лише нові специфікації, SSD без змін", HERE / "uc_specs_v4.md", [P62 / "ssd_uc3_6.puml", P62 / "ssd_uc7_8.puml"])
run("нові специфікації й доповнені SSD", HERE / "uc_specs_v4.md", [HERE / "ssd_uc3_6.puml", HERE / "ssd_uc7_8.puml"])

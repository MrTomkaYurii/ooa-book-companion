"""Завдання 6.2-6. скасуватиОператором лише в контексті «Замовлення» + обробка події в «Платежах».

  python solutions/ch06/6.2/task6.py

Крок А: нові контракти зі СТАРИМИ інваріантами — видно, які інваріанти порушуються між двома операціями.
Крок Б: П2 послаблено («скасоване без повернення допустиме, доки подію не оброблено»).
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P62 = ROOT / "chapters/ch06/code/p62-uk"
OUT = HERE / "boundary"
OUT.mkdir(exist_ok=True)
sys.stdout.reconfigure(encoding="utf-8")


def sub(text, old, new, count=1):
    assert text.count(old) == count, (old, text.count(old))
    return text.replace(old, new)


def write(name, text):
    (OUT / name).write_text(text, encoding="utf-8", newline="\n")
    return OUT / name


domain = (P62 / "domain_v5.puml").read_text(encoding="utf-8")
domain = sub(domain, "class Доставка {", "class ЗамовленняСкасовано {\n  номер : String\n  сума : Real\n"
             "  онлайнСплачено : Boolean\n  причина : String\n  час : ДатаЧас\n  оброблено : Boolean\n}\nclass Доставка {")
domain = sub(domain, "@enduml", 'Замовлення "1" -- "0..1" ЗамовленняСкасовано : породжує >\n@enduml')

contracts = (P62 / "contracts_v2.ct").read_text(encoding="utf-8")
contracts = sub(contracts, "ролі:\n", "ролі:\n  Замовлення -- ЗамовленняСкасовано : замовлення / скасування\n")
start = contracts.index("операція скасуватиОператором(")
end = contracts.index("\nкінець", start) + len("\nкінець")
NEW = """операція скасуватиОператором(замовлення : Замовлення, причина : String)
  прецедент: UC5, розширення 2б (UC12, UC13)
  вимоги: СВ-07, СВ-21
  актор: Оператор підтримки
  подія: скасувати
  pre П1_готуєтьсяАбоГотово: замовлення.статус = СтатусЗамовлення::готується or замовлення.статус = СтатусЗамовлення::готово
  pre П2_причина: причина.size() > 0
  ефект:
    створити е : ЗамовленняСкасовано
    встановити е.номер := замовлення.номер
    встановити е.сума := замовлення.сума
    встановити е.онлайнСплачено := замовлення.платежі->notEmpty()
    встановити е.причина := причина
    встановити е.час := тепер()
    встановити е.оброблено := false
    звʼязати замовлення.скасування := е
    встановити замовлення.статус := СтатусЗамовлення::скасовано
  post Q1_скасовано: замовлення.статус = СтатусЗамовлення::скасовано
  post Q2_подіяСтворена: замовлення.скасування.oclIsNew() and not замовлення.скасування.оброблено
кінець

операція обробитиСкасуванняЗамовлення(подія : ЗамовленняСкасовано)
  прецедент: UC13
  вимоги: СВ-06
  актор: Платіжний провайдер
  pre П1_щеНеОброблена: not подія.оброблено
  ефект:
    якщо подія.онлайнСплачено:
      створити п : Платіж
      встановити п.вид := ВидПлатежу::повернення
      встановити п.сума := подія.сума
      встановити п.час := тепер()
      нехай з := подія.замовлення
      звʼязати з.платежі += п
    встановити подія.оброблено := true
  post Q1_оброблено: подія.оброблено
  post Q2_повернення: подія.онлайнСплачено implies подія.замовлення.платежі->exists(п | п.вид = ВидПлатежу::повернення and п.сума = подія.сума)
кінець"""
contracts = contracts[:start] + NEW + contracts[end:]

ocl = (P62 / "delivery_v3.ocl").read_text(encoding="utf-8")
P2 = "inv П2_скасованеБезСписання:\n    self.статус = СтатусЗамовлення::скасовано\n"
weak = sub(ocl, P2, "inv П2_скасованеБезСписання:\n    (self.статус = СтатусЗамовлення::скасовано\n"
                    "      and (self.скасування = null or self.скасування.оброблено))\n")

sc = json.loads((P62 / "с6_оператор.json").read_text(encoding="utf-8"))
sc["сегменти"].append({"ssd": "ssd_uc13.puml", "кроки": [
    {"оп": "обробитиСкасуванняЗамовлення", "арг": {"подія": "@зам2"}, "очікування": "успіх"},
    {"оп": "обробитиСкасуванняЗамовлення", "арг": {"подія": "@зам2"},
     "очікування": "відмова: П1_щеНеОброблена"}]})
sc["назва"] = "скасування оператором і обробка події в «Платежах» (з повторною доставкою події)"
scenario = write("с11_межа_контекстів.json", json.dumps(sc, ensure_ascii=False, indent=1) + "\n")
write("snapshot0.json", (P62 / "snapshot0.json").read_text(encoding="utf-8"))
ssd13 = write("ssd_uc13.puml", """@startuml ssd_uc13
' прецедент: UC13
skinparam monochrome true
hide footbox
actor "Платіжний провайдер" as П
participant ":Платформа доставки" as С <<система>>
loop повторна доставка події
  П -> С : обробитиСкасуванняЗамовлення(подія)
  С --> П : прийнято
end
@enduml
""")
d, c = write("domain_boundary.puml", domain), write("contracts_boundary.ct", contracts)


def check(label, ocl_text, tag):
    o = write(f"{tag}.ocl", ocl_text)
    SSD = [P62 / f"ssd_uc{x}.puml" for x in ("1", "2", "4", "5")] + [HERE / "ssd_uc3_6.puml", HERE / "ssd_uc7_8.puml", ssd13]
    args = [sys.executable, "-I", ROOT / "tools/ssd_check_uk.py", "--model", d, "--sm",
            ROOT / "chapters/ch05/code/p54-uk/order_states_v5.puml", "--ocl", o, "--uc",
            ROOT / "chapters/ch04/code/p43-uk/uc_v3_client.puml", ROOT / "chapters/ch04/code/p43-uk/uc_v3_seller_courier.puml",
            "--specs", HERE / "uc_specs_v4.md", "--contracts", c, "--ssd", *SSD, "--scenario", scenario]
    out = subprocess.run([str(x) for x in args], capture_output=True, encoding="utf-8").stdout
    write(f"report_{tag}.out.txt", out.replace(str(ROOT), "."))
    if "Сценарій с11" not in out:
        print(out[-1500:])
        return
    table = out[out.index("Сценарій с11"):out.index("Зауваження:")]
    print(f"===== {label}")
    print("\n".join(x for x in table.splitlines() if "скасува" in x.lower() or "обробити" in x))
    print(out[out.index("Зауваження:"):].rstrip())


check("А. старі інваріанти", ocl, "strict")
check("Б. П2 послаблено на час між скасуванням і обробкою події", weak, "weak")

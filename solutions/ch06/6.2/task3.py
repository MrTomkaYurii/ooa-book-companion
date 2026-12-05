"""Завдання 6.2-3. Операція змінитиЦіну, сценарій і виявлення підміни копії ціни навігацією.

  python solutions/ch06/6.2/task3.py

Три реалізації: (0) правильна; (1) зіпсований ефект — зміна ціни переписує ціни в позиціях;
(2) «навігація замість копії» — /сума обчислюється за поточною ціною товару (п.товар.ціна).
Кожна виконується з інваріантом ІЦ і постумовою Q2 та без них.
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P62 = ROOT / "chapters/ch06/code/p62-uk"
OUT = HERE / "price"
OUT.mkdir(exist_ok=True)
sys.stdout.reconfigure(encoding="utf-8")


def sub(text, old, new, count=1):
    assert text.count(old) == count, old
    return text.replace(old, new)


def write(name, text):
    (OUT / name).write_text(text, encoding="utf-8", newline="\n")
    return OUT / name


INVARIANT = """context Замовлення
inv ІЦ_сумаЗбігаєтьсяЗОплаченою:
    (self.статус <> СтатусЗамовлення::скасовано
      and self.платежі->select(п | п.вид = ВидПлатежу::оплата)->notEmpty())
      implies self.платежі->select(п | п.вид = ВидПлатежу::оплата)->collect(п | п.сума)->sum() = self.сума

endpackage"""
Q2 = "  post Q2_історичніЦіниНезмінні: товар.позиції->forAll(п | п.ціна = п.ціна@pre)\n"


def contract(broken_effect, with_q2):
    effect = "    встановити товар.ціна := ціна\n"
    if broken_effect:
        effect += "    для п in товар.позиції:\n      встановити п.ціна := ціна\n"
    return ("\nоперація змінитиЦіну(товар : Товар, ціна : Real)\n  прецедент: UC10\n  актор: Продавець\n"
            "  pre П1_додатна: ціна > 0\n  ефект:\n" + effect + "  post Q1_новаЦіна: товар.ціна = ціна\n"
            + (Q2 if with_q2 else "") + "кінець\n")


base_contracts = (P62 / "contracts_v2.ct").read_text(encoding="utf-8")
base_ocl = (P62 / "delivery_v3.ocl").read_text(encoding="utf-8")
write("ssd_uc10.puml", """@startuml ssd_uc10
' прецедент: UC10
skinparam monochrome true
hide footbox
actor "Продавець" as Пр
participant ":Платформа доставки" as С <<система>>
Пр -> С : змінитиЦіну(товар, ціна)
С --> Пр : ціну змінено
@enduml
""")
full = json.loads((P62 / "с1_картка.json").read_text(encoding="utf-8"))
change = {"ssd": "ssd_uc10.puml", "кроки": [{"оп": "змінитиЦіну", "арг": {"товар": "@т1", "ціна": 250},
                                           "очікування": "успіх"}]}
segments = full["сегменти"]
at = next(i for i, s in enumerate(segments) if s["ssd"] == "ssd_uc7_8.puml")
full["сегменти"] = segments[:at] + [change] + segments[at:]
full["назва"] = "Оформлення → оплата → зміна ціни товару → доставка"
scenario = write("с9_зміна_ціни.json", json.dumps(full, ensure_ascii=False, indent=1) + "\n")
write("snapshot0.json", (P62 / "snapshot0.json").read_text(encoding="utf-8"))
SSD = [P62 / f"ssd_uc{x}.puml" for x in ("1", "2", "4", "5")] + [HERE / "ssd_uc3_6.puml", HERE / "ssd_uc7_8.puml", OUT / "ssd_uc10.puml"]

print(f"{'реалізація':<44}{'перевірки':<16}результат")
for label, broken_effect, navigation in (("0. правильна", False, False),
                                         ("1. ефект переписує ціни в позиціях", True, False),
                                         ("2. /сума через поточну ціну товару", False, True)):
    for checks, with_checks in (("з ІЦ і Q2", True), ("без ІЦ і Q2", False)):
        ocl = base_ocl
        if navigation:
            ocl = sub(ocl, "derive: self.позиції->collect(п | п.ціна * п.кількість)->sum()",
                      "derive: self.позиції->collect(п | п.товар.ціна * п.кількість)->sum()")
        if with_checks:
            ocl = sub(ocl, "endpackage", INVARIANT)
        tag = f"{label[0]}_{'with' if with_checks else 'without'}"
        o = write(f"{tag}.ocl", ocl)
        c = write(f"{tag}.ct", base_contracts + contract(broken_effect, with_checks))
        args = [sys.executable, "-I", ROOT / "tools/ssd_check_uk.py", "--model", P62 / "domain_v5.puml", "--sm",
                ROOT / "chapters/ch05/code/p54-uk/order_states_v5.puml", "--ocl", o, "--uc",
                ROOT / "chapters/ch04/code/p43-uk/uc_v3_client.puml", ROOT / "chapters/ch04/code/p43-uk/uc_v3_seller_courier.puml",
                "--specs", HERE / "uc_specs_v4.md", "--contracts", c, "--ssd", *SSD, "--scenario", scenario]
        out = subprocess.run([str(a) for a in args], capture_output=True, encoding="utf-8").stdout
        write(f"{tag}.out.txt", out.replace(str(ROOT), "."))
        found = [x.strip() for x in out.splitlines() if x.strip().startswith("[КО")]
        summary = f"виявлено, зауважень {len(found)}" if found else "НЕ виявлено"
        if label.startswith("0"):
            summary = "чисто" if not found else f"ХИБНЕ СПРАЦЮВАННЯ: {len(found)}"
        print(f"{label:<44}{checks:<16}{summary}")
        for x in found[:4]:
            print("      " + x[:170])

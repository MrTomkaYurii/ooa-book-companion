"""Завдання 6.2-4. Курʼєр підтверджує отримання раніше за готовність: два способи в контрактах.

  python solutions/ch06/6.2/task4.py

(а) ознака Доставка.курʼєрПідтвердив і умовні ефекти (забратиЗамовлення приймається в «готується»,
    позначитиГотовим переводить одразу в «переданоКурʼєру»);
(б) відмова: контракти не змінюються, курʼєр повторює підтвердження після готовності.
"""
import difflib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P62 = ROOT / "chapters/ch06/code/p62-uk"
OUT = HERE / "defer"
OUT.mkdir(exist_ok=True)
sys.stdout.reconfigure(encoding="utf-8")


def sub(text, old, new, count=1):
    assert text.count(old) == count, (old, text.count(old))
    return text.replace(old, new)


def write(name, text):
    (OUT / name).write_text(text, encoding="utf-8", newline="\n")
    return OUT / name


contracts = (P62 / "contracts_v2.ct").read_text(encoding="utf-8")
domain = (P62 / "domain_v5.puml").read_text(encoding="utf-8")

# ---------- (а) ----------
domain_a = sub(domain, "  фактичнийЧас : ДатаЧас [0..1]\n}", "  фактичнийЧас : ДатаЧас [0..1]\n  курʼєрПідтвердив : Boolean\n}")
a = sub(contracts, "    встановити д.плановийЧас := черезХв(45)\n",
        "    встановити д.плановийЧас := черезХв(45)\n    встановити д.курʼєрПідтвердив := false\n")
a = sub(a, """    встановити замовлення.статус := СтатусЗамовлення::готово
  post Q1_готово: замовлення.статус = СтатусЗамовлення::готово
""", """    якщо замовлення.доставка.курʼєрПідтвердив:
      встановити замовлення.статус := СтатусЗамовлення::переданоКурʼєру
    якщо not замовлення.доставка.курʼєрПідтвердив:
      встановити замовлення.статус := СтатусЗамовлення::готово
  post Q1_готовоАбоПередано: if замовлення.доставка.курʼєрПідтвердив then замовлення.статус = СтатусЗамовлення::переданоКурʼєру else замовлення.статус = СтатусЗамовлення::готово endif
""")
a = sub(a, """  pre П1_готово: замовлення.статус = СтатусЗамовлення::готово
  pre П2_свійКурʼєр""", """  pre П1_готовоАбоГотується: замовлення.статус = СтатусЗамовлення::готово or замовлення.статус = СтатусЗамовлення::готується
  pre П2_свійКурʼєр""")
a = sub(a, """    встановити замовлення.статус := СтатусЗамовлення::переданоКурʼєру
  post Q1_передано: замовлення.статус = СтатусЗамовлення::переданоКурʼєру
""", """    нехай д := замовлення.доставка
    якщо замовлення.статус = СтатусЗамовлення::готується:
      встановити д.курʼєрПідтвердив := true
    якщо замовлення.статус = СтатусЗамовлення::готово:
      встановити замовлення.статус := СтатусЗамовлення::переданоКурʼєру
  post Q1_переданоАбоВідкладено: if замовлення.статус@pre = СтатусЗамовлення::готово then замовлення.статус = СтатусЗамовлення::переданоКурʼєру else замовлення.доставка.курʼєрПідтвердив endif
""")

card = json.loads((P62 / "с1_картка.json").read_text(encoding="utf-8"))
pickup = next(s for s in card["сегменти"] if s["ssd"] == "ssd_uc7_8.puml")
ready_step, take = pickup["кроки"]


def scenario(name, steps):
    sc = json.loads(json.dumps(card))
    at = next(i for i, s in enumerate(sc["сегменти"]) if s["ssd"] == "ssd_uc7_8.puml")
    sc["сегменти"][at]["кроки"] = steps
    sc["назва"] = name
    return write(name + ".json", json.dumps(sc, ensure_ascii=False, indent=1) + "\n")


early = dict(take)
refused = dict(take, очікування="відмова: П1_готово")
sc_a = scenario("с10а_ранній_курʼєр_ознака", [early, ready_step])
sc_b = scenario("с10б_ранній_курʼєр_відмова", [refused, ready_step, take])
write("snapshot0.json", (P62 / "snapshot0.json").read_text(encoding="utf-8"))

ssd = (HERE / "ssd_uc7_8.puml").read_text(encoding="utf-8")
ssd = sub(ssd, "Пр -> С : позначитиГотовим(замовлення)\n",
          "opt UC7.1а: курʼєр підтверджує раніше готовності\n  Кр -> С : забратиЗамовлення(замовлення, курʼєр, код)\nend\n"
          "Пр -> С : позначитиГотовим(замовлення)\n")
write("ssd_uc7_8.puml", ssd)


def check(model_text, contract_text, sc, tag):
    d, c = write(f"domain_{tag}.puml", model_text), write(f"contracts_{tag}.ct", contract_text)
    SSD = [P62 / f"ssd_uc{x}.puml" for x in ("1", "2", "4", "5")] + [HERE / "ssd_uc3_6.puml", OUT / "ssd_uc7_8.puml"]
    args = [sys.executable, "-I", ROOT / "tools/ssd_check_uk.py", "--model", d, "--sm",
            ROOT / "chapters/ch05/code/p54-uk/order_states_v5.puml", "--ocl", P62 / "delivery_v3.ocl", "--uc",
            ROOT / "chapters/ch04/code/p43-uk/uc_v3_client.puml", ROOT / "chapters/ch04/code/p43-uk/uc_v3_seller_courier.puml",
            "--specs", HERE / "uc_specs_v4.md", "--contracts", c, "--ssd", *SSD, "--scenario", sc]
    out = subprocess.run([str(x) for x in args], capture_output=True, encoding="utf-8").stdout
    write(f"report_{tag}.out.txt", out.replace(str(ROOT), "."))
    table = out[out.index("Сценарій с10"):out.index("Зауваження:")]
    print("\n".join(x for x in table.splitlines() if any(k in x for k in ("Сценарій", "забрати", "Готовим"))))
    print(out[out.index("Зауваження:"):].rstrip())


def changed(old, new):
    return sum(1 for l in difflib.unified_diff(old.splitlines(), new.splitlines(), lineterm="", n=0)
               if l[:1] in "+-" and not l.startswith(("+++", "---")))


print("===== (а) ознака й умовні ефекти")
check(domain_a, a, sc_a, "a")
print(f"змінених рядків: модель {changed(domain, domain_a)}, контракти {changed(contracts, a)}")
print("===== (б) відмова й повторне підтвердження")
check(domain, contracts, sc_b, "b")
print("змінених рядків: модель 0, контракти 0")

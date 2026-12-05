"""Завдання 6.4-2. Негативні сценарії для ssd_check.py і мутанти С3 та С7.

  python solutions/ch06/6.4/negative.py

Розширення формату: сегмент сценарію з полем "траса": "недопустима" не виконується; перевіряється лише,
що перелічена послідовність операцій НЕ входить у множину трас SSD (порушення — СП11н).
Звичайні сегменти виконує tools/ssd_check.py без змін; негативні дані задаються наявним
очікуванням «відмова: <передумова>».
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import ssd_check_uk as ssd_check  # noqa: E402

P54, P62 = ROOT / "chapters/ch05/code/p54-uk", ROOT / "chapters/ch06/code/p62-uk"
SSD = ["ssd_uc1.puml", "ssd_uc2.puml", "ssd_uc3_6.puml", "ssd_uc7_8.puml", "ssd_uc4.puml", "ssd_uc5.puml"]
SCEN = ["с1_картка.json", "с2_готівка.json", "с3_мінсума.json", "с4_таймаут.json", "с5_скасування.json",
        "с6_оператор.json"]


def trace_set(path):
    d = ssd_check.parse_ssd(path)
    return {t for t, _ in ssd_check.traces(d["root"], ssd_check.system_alias(d))}


def oracle(folder, extra=()):
    """Повертає список помилок: звичайні зауваження ssd_check і порушення негативних трас СП11н."""
    errors, scenarios = [], [folder / s for s in SCEN]
    for source in extra:
        data = json.loads(Path(source).read_text(encoding="utf-8"))
        positive = []
        for segment in data["сегменти"]:
            if segment.get("траса") != "недопустима":
                positive.append(segment)
                continue
            ops = tuple(step["оп"] for step in segment["кроки"])
            if ops in trace_set(folder / segment["ssd"]):
                errors.append(f"СП11н {Path(source).stem}: траса {' → '.join(ops)} мала бути недопустимою")
        if positive:
            target = folder / Path(source).name
            target.write_text(json.dumps(dict(data, сегменти=positive), ensure_ascii=False), encoding="utf-8")
            scenarios.append(target)
    args = [sys.executable, "-I", ROOT / "tools/ssd_check_uk.py", "--model", folder / "domain_v5.puml",
            "--sm", P54 / "order_states_v5.puml", "--ocl", folder / "delivery_v3.ocl",
            "--uc", ROOT / "chapters/ch04/code/p43-uk/uc_v3_client.puml",
            ROOT / "chapters/ch04/code/p43-uk/uc_v3_seller_courier.puml", "--specs", P54 / "uc_specs_v3.md",
            "--contracts", folder / "contracts_v2.ct", "--ssd", *[folder / s for s in SSD],
            "--scenario", *scenarios]
    out = subprocess.run([str(a) for a in args], capture_output=True, encoding="utf-8").stdout
    errors += [x.strip() for x in out.split("Зауваження:")[-1].splitlines() if "помилка:" in x]
    return errors


# виправлена SSD UC2: break стоїть ПЕРЕД успішною оплатою, тому перериває її
FIXED_BODY = """loop 3а: доки провайдер відхиляє платіж
  К -> С : оплатитиЗамовлення(замовлення)
  П ->> С : платіжВідхилено(замовлення, причина)
  С --> К : причинаВідмови
end
break *а: минуло 15 хв від часуСтворення без підтвердження
  opt платіж запитано, відповіді немає
    К -> С : оплатитиЗамовлення(замовлення)
  end
  [->> С : скасуватиНеоплачене(замовлення)
  С --> К : повідомленняПроСкасування
end
К -> С : оплатитиЗамовлення(замовлення)
activate С
С ->> П : запитатиПлатіж(номер, сума)
deactivate С
П ->> С : платіжПідтверджено(замовлення, сума)
С --> К : підтвердженняОплати
"""


def fixed_ssd(text):
    start, end = text.index("loop "), text.index("note over")
    return text[:start] + FIXED_BODY + text[end:]


NEG_C3 = {"назва": "після тайм-ауту оплата неможлива", "знімок": "snapshot0.json", "сегменти": [
    {"ssd": "ssd_uc2.puml", "траса": "недопустима",
     "кроки": [{"оп": o} for o in ("скасуватиНеоплачене", "оплатитиЗамовлення", "платіжПідтверджено")]},
    {"ssd": "ssd_uc2.puml", "траса": "недопустима",
     "кроки": [{"оп": o} for o in ("оплатитиЗамовлення", "платіжПідтверджено", "скасуватиНеоплачене")]}]}


def negative_c7():
    data = json.loads((P62 / "с1_картка.json").read_text(encoding="utf-8"))
    order_segment = data["сегменти"][0]
    steps = [{"оп": "оплатитиЗамовлення", "арг": {"замовлення": "@з1"}, "очікування": "успіх"},
             {"оп": "платіжПідтверджено", "арг": {"замовлення": "@з1", "сума": 1},
              "очікування": "відмова: П3_повнаСума"}]
    return {"назва": "часткова оплата має бути відхилена", "знімок": "snapshot0.json",
            "годинник": data.get("годинник"), "крок_хв": data.get("крок_хв", 5),
            "сегменти": [order_segment, {"ssd": "ssd_uc2.puml", "кроки": steps}]}


def write_scenarios():
    paths = []
    for name, data in (("н1_після_таймауту.json", NEG_C3), ("н2_часткова_оплата.json", negative_c7())):
        path = HERE / name
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        paths.append(path)
    return paths


def variant(base, name, mutate=None, file=None, fix=False):
    folder = base / name
    shutil.copytree(P62, folder)
    if fix:
        target = folder / "ssd_uc2.puml"
        target.write_text(fixed_ssd(target.read_text(encoding="utf-8")), encoding="utf-8")
    if mutate:
        target = folder / file
        old = target.read_text(encoding="utf-8")
        new = mutate(old)
        assert new != old, name
        target.write_text(new, encoding="utf-8")
    return folder


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.path.insert(0, str(ROOT / "chapters/ch06/code/p64-uk"))
    import mutate_behavior as mb

    mutants = {m[0]: m[3] for m in mb.SSDM}
    scenarios = write_scenarios()
    base = Path(tempfile.mkdtemp(prefix="neg_"))
    (HERE / "ssd_uc2_fixed.puml").write_text(fixed_ssd((P62 / "ssd_uc2.puml").read_text(encoding="utf-8")),
                                             encoding="utf-8", newline="\n")
    print("== 1. С3 на SSD книги: множини трас")
    original = trace_set(P62 / "ssd_uc2.puml")
    folder = variant(base, "c3", mutants["С3"][1], mutants["С3"][0])
    mutant = trace_set(folder / "ssd_uc2.puml")
    print(f"   еталон {len(original)} трас, мутант {len(mutant)}; множини збігаються: {original == mutant}")
    for ops in (("скасуватиНеоплачене", "оплатитиЗамовлення"),
                ("оплатитиЗамовлення", "платіжПідтверджено", "скасуватиНеоплачене")):
        print(f"   {' → '.join(ops)}: еталон {'допускає' if ops in original else 'не допускає'}")
    fixed = trace_set(HERE / "ssd_uc2_fixed.puml")
    opt = lambda t: t.replace("break *а:", "opt *а:")
    folder = variant(base, "c3fixed", opt, "ssd_uc2.puml", fix=True)
    print("== 2. Виправлена SSD: break перед успішною оплатою")
    print(f"   еталон {len(fixed)} трас, мутант break→opt {len(trace_set(folder / 'ssd_uc2.puml'))}; "
          f"збігаються: {fixed == trace_set(folder / 'ssd_uc2.puml')}")
    print("== 3. Повний прогін: старі сценарії та старі плюс два негативні")
    rows = (("SSD книги", {}), ("SSD книги + С3", {"mutate": mutants["С3"][1], "file": mutants["С3"][0]}),
            ("виправлена", {"fix": True}), ("виправлена + С3", {"fix": True, "mutate": opt, "file": "ssd_uc2.puml"}),
            ("виправлена + С7", {"fix": True, "mutate": mutants["С7"][1], "file": mutants["С7"][0]}))
    for i, (label, kwargs) in enumerate(rows):
        old = oracle(variant(base, f"old{i}", **kwargs))
        new = oracle(variant(base, f"new{i}", **kwargs), scenarios)
        print(f"   {label:<18} помилок: без негативних {len(old)}, з негативними {len(new)}")
        for item in new:
            print("      " + item.replace(str(base), "")[:170])
    shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    main()

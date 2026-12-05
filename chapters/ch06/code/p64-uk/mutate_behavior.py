"""Підрозділ 6.4. Мутаційна оцінка оракулів для поведінкових моделей, згенерованих LLM.

  python -I chapters/ch06/code/p64/mutate_behavior.py [--json out.json]

У три перевірені моделі поведінки кейсу — діаграму діяльності v2 (підрозділ 6.1), SSD і контракти v2
(підрозділ 6.2) та ієрархічний автомат v6 (підрозділ 6.3) — по черзі вносяться типові помилки, які дослідження
2024–2026 рр. фіксують у поведінкових моделях, згенерованих LLM (категорії К1–К10, табл. 6.32).
Для кожного мутанта запускаються ті самі оракули, що й для еталона:
  діяльність — tools/activity_check.py (АД1–АД10, гра токенів, узгодженість з автоматом v5);
  SSD і контракти — tools/ssd_check.py (СП1–СП11, КО1–КО9, виконання шести сценаріїв);
  автомат — tools/hsm.py check (СА1–СА10, узгодженість з контрактами) і hsm.py diff щодо v5 (9 сценаріїв).
Мутант вважається виявленим, якщо змінився набір зауважень (кількість за правилами) або множина сценаріїв,
у яких автомат розходиться з v5. Окремо фіксується, чи виявлено його статично, лише виконанням чи обома способами.
Мутація того, чого не перевіряє жоден оракул, лишається «живою»: її може знайти лише рецензент.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
T = ROOT / "tools"
P54, P61, P62, P63 = (ROOT / "chapters/ch05/code/p54-uk", ROOT / "chapters/ch06/code/p61-uk", ROOT / "chapters/ch06/code/p62-uk",
                      ROOT / "chapters/ch06/code/p63-uk")
STATIC_SSD = re.compile(r"^(СП([1-9]|10)|КО[012349])$")


def run(args):
    r = subprocess.run([sys.executable, "-I"] + [str(a) for a in args], capture_output=True, text=True,
                       encoding="utf-8")
    return r.stdout


def rules(out, pat=r"\[(\w+\d+)\]"):
    c = {}
    for m in re.finditer(pat, out):
        c[m.group(1)] = c.get(m.group(1), 0) + 1
    return c


# ------------------------------------------------------------------ діяльність
def act_oracle(path):
    out = run([T / "activity_check_uk.py", path, "--domain", P54 / "domain_v4.puml", "--sm", P54 / "order_states_v5.puml"])
    c = {}
    for m in re.finditer(r"\[(?:НІ|ні|так)\s*\] (АД\d+): зауважень (\d+)", out):
        if int(m.group(2)):
            c[m.group(1)] = int(m.group(2))
    return c, lambda k: k in {"АД4", "АД6", "АД7", "АД8"}   # правила, що спираються на гру токенів (виконання)


def sub(pattern, repl, count=1):
    return lambda t: re.sub(pattern, repl, t, count=count, flags=re.M)


ACT = [
    ("Д1", "К1", "пропущено область переривання R1 (тайм-аут онлайн-оплати)", sub(r"^область R1:.*\n", "")),
    ("Д2", "К2", "зʼєднання гілок кухні й курʼєра замінено злиттям", sub(r"^(вузол зʼ1\s+)зʼєднання", r"\1злиття")),
    ("Д3", "К2", "злиття гілок оплати замінено зʼєднанням", sub(r"^(вузол з1\s+)злиття", r"\1зʼєднання")),
    ("Д4", "К3", "переплутано порядок станів «готово» і «переданоКурʼєру»",
     lambda t: t.replace('"Замовлення [готово]"', '"@@"').replace('"Замовлення [переданоКурʼєру]"',
                                                                     '"Замовлення [готово]"').replace('"@@"', '"Замовлення [переданоКурʼєру]"')),
    ("Д5", "К6", "пропущено гілку else рішення про спосіб оплати", sub(r"^потік р1 -> а2 \[else\]", "потік р1 -> а2")),
    ("Д6", "К10", "літерал умови не з переліку («готівкою»)", sub(r"\[спосібОплати = готівка\]", "[спосібОплати = готівкою]")),
    ("Д7", "К9", "вигаданий стан обʼєкта «очікуєКурʼєра»", sub(r'"Замовлення \[готово\]"', '"Замовлення [очікуєКурʼєра]"')),
    ("Д8", "К1", "пропущено дію «Отримати готівку» (обидві гілки ведуть одразу до злиття)",
     lambda t: re.sub(r"^потік а11 -> з2\n", "", re.sub(r"^потік р2 -> а11 (\[[^\]]+\])", r"потік р2 -> з2 \1",
                                                       re.sub(r"^вузол а11 .*\n", "", t, flags=re.M), flags=re.M), flags=re.M)),
    ("Д9", "К4", "дію «Підтвердити платіж» віднесено до доріжки клієнта",
     lambda t: t.replace("доріжка Клієнт: а1, а2, с1", "доріжка Клієнт: а1, а2, а3, с1").replace(
         "доріжка Платіжний провайдер: а3, о2", "доріжка Платіжний провайдер: о2")),
    ("Д10", "К5", "тайм-аут оплати 30 хв замість 15 хв", lambda t: t.replace('подіяЧасу    "15 хв"', 'подіяЧасу    "30 хв"')),
]

# ------------------------------------------------------------------ SSD і контракти
SSD = ["ssd_uc1.puml", "ssd_uc2.puml", "ssd_uc3_6.puml", "ssd_uc7_8.puml", "ssd_uc4.puml", "ssd_uc5.puml"]
SCEN = ["с1_картка.json", "с2_готівка.json", "с3_мінсума.json", "с4_таймаут.json", "с5_скасування.json",
        "с6_оператор.json"]


def ssd_oracle(d):
    out = run([T / "ssd_check_uk.py", "--model", d / "domain_v5.puml", "--sm", P54 / "order_states_v5.puml",
               "--ocl", d / "delivery_v3.ocl", "--uc", ROOT / "chapters/ch04/code/p43-uk/uc_v3_client.puml",
               ROOT / "chapters/ch04/code/p43-uk/uc_v3_seller_courier.puml", "--specs", P54 / "uc_specs_v3.md",
               "--contracts", d / "contracts_v2.ct", "--ssd"] + [d / s for s in SSD] + ["--scenario"] +
              [d / s for s in SCEN])
    c = rules(out.split("Зауваження:")[-1])
    return c, lambda k: not STATIC_SSD.match(k)


def in_file(name, f):
    return (name, f)


SSDM = [
    ("С1", "К4", "внутрішня лінія життя БазаДаних у SSD UC1",
     in_file("ssd_uc1.puml", lambda t: t.replace('participant ":Платформа доставки" as С <<система>>',
                                                 'participant ":Платформа доставки" as С <<система>>\ndatabase "БазаДаних" as БД')
             .replace("activate С\n", "activate С\nС -> БД : зберегти(замовлення)\n"))),
    ("С2", "К1", "пропущено альтернативу 4а в SSD UC1",
     in_file("ssd_uc1.puml", lambda t: re.sub(r"alt 4а:.*?\n(.*?)else інакше\n(.*?)end\n", r"\2", t, flags=re.S))),
    ("С3", "К2", "break тайм-ауту замінено на opt (взаємодія не завершується)",
     in_file("ssd_uc2.puml", lambda t: t.replace("break *а:", "opt *а:"))),
    ("С4", "К3", "відповідь провайдера раніше за запит клієнта",
     in_file("ssd_uc2.puml", lambda t: re.sub(r"(  К -> С : оплатитиЗамовлення\(замовлення\)\n)(.*?)(  end\n)",
                                              lambda m: m.group(2) + m.group(1) + m.group(3), t, count=1, flags=re.S))),
    ("С5", "К7", "контракт оформлення не утворює звʼязку з продавцем",
     in_file("contracts_v2.ct", lambda t: t.replace("    звʼязати з.продавець := продавець\n", "", 1))),
    ("С6", "К6", "передумова прийняття без умови оплати готівкою",
     in_file("contracts_v2.ct", lambda t: t.replace(
         "замовлення.статус = СтатусЗамовлення::оплачено or (замовлення.статус = СтатусЗамовлення::створено and замовлення.спосібОплати = СпосібОплати::готівка)",
         "замовлення.статус = СтатусЗамовлення::оплачено or замовлення.статус = СтатусЗамовлення::створено"))),
    ("С7", "К5", "пропущено перевірку суми платежу (П3_повнаСума)",
     in_file("contracts_v2.ct", lambda t: t.replace("  pre П3_повнаСума: сума = замовлення.сума\n", ""))),
    ("С8", "К9", "вигаданий атрибут Замовлення.пріоритет у контракті",
     in_file("contracts_v2.ct", lambda t: t.replace("    встановити з.номер := новийНомер()\n",
                                                    "    встановити з.номер := новийНомер()\n    встановити з.пріоритет := 1\n", 1))),
    ("С9", "К10", "синонім операції в SSD («створитиЗамовлення»)",
     in_file("ssd_uc1.puml", lambda t: t.replace("К -> С : оформитиЗамовлення(", "К -> С : створитиЗамовлення("))),
    ("С10", "К7", "контракт скасування клієнтом без повернення коштів",
     in_file("contracts_v2.ct", lambda t: re.sub(r"(операція скасуватиЗамовлення.*?ефект:\n)    якщо .*?\n(?:      .*\n)+",
                                                 r"\1", t, count=1, flags=re.S))),
]

# ------------------------------------------------------------------ автомат
HSC = sorted(str(p) for p in P63.glob("ш*.json"))


def hsm_oracle(path):
    chk = run([T / "hsm_uk.py", "check", path, "--contracts", P62 / "contracts_v2.ct", "--model", P62 / "domain_v5.puml"])
    c = rules(chk.split("Зауваження:")[-1])
    dif = run([T / "hsm_uk.py", "diff", P54 / "order_states_v5.puml", path] + HSC + ["--model", P62 / "domain_v5.puml"])
    bad = sorted(re.findall(r"\s(ш\d)_\S+: .*РОЗБІЖНІСТЬ", dif))
    c["розбіжності"] = ",".join(bad)
    return c, lambda k: k == "розбіжності"


SM = [
    ("А1", "К8", "пропущено відкладення курʼєрЗабрав у «готується»",
     lambda t: t.replace("  state готується : defer / курʼєрЗабрав\n", "")),
    ("А2", "К8", "регіон «Курʼєр» без початкового псевдостану", lambda t: t.replace("  [*] --> пошукКурʼєра\n", "")),
    ("А3", "К6", "загублено умову готівки на продавецьПрийняв зі «створено»",
     lambda t: t.replace("створено --> Виконання : продавецьПрийняв [спосібОплати = готівка]",
                         "створено --> Виконання : продавецьПрийняв")),
    ("А4", "К6", "загублено умову на стани регіонів для курʼєрЗабрав",
     lambda t: t.replace(" [oclIsInState(готово) and oclIsInState(курʼєрПризначений)]", "")),
    ("А5", "К7", "пропущено дію повернутиКошти при скасуванні оплаченого",
     lambda t: t.replace("оплачено --> скасовано : скасувати / повернутиКошти", "оплачено --> скасовано : скасувати")),
    ("А6", "К2", "другий перехід скасування з «оплачено» з іншою дією",
     lambda t: t.replace("оплачено --> скасовано : скасувати / повернутиКошти",
                         "оплачено --> скасовано : скасувати / повернутиКошти\nоплачено --> скасовано : скасувати / компенсуватиПродавцю")),
    ("А7", "К5", "тайм-аут оплати after(30 хв) замість after(15 хв)", lambda t: t.replace("after(15 хв)", "after(30 хв)")),
    ("А8", "К9", "вигаданий недосяжний стан «очікуєКурʼєра»",
     lambda t: t.replace("  state готується : exit / звільнитиКухню\n",
                         "  state готується : exit / звільнитиКухню\n  state очікуєКурʼєра\n")),
    ("А9", "К3", "хибний тригер: готово за подією прийнятиПризначення",
     lambda t: t.replace("готується --> готово : продавецьПозначивГотовим", "готується --> готово : прийнятиПризначення")),
    ("А10", "К8", "doActivity приготування з переходом завершення замість події продавця",
     lambda t: t.replace("готується --> готово : продавецьПозначивГотовим",
                         "state готується : do / приготування\n  готується --> готово")),
]


def detect(base, mut, dyn_keys):
    keys = set(base) | set(mut)
    changed = {k for k in keys if base.get(k) != mut.get(k)}
    if not changed:
        return "НІ", changed
    dyn = {k for k in changed if dyn_keys(k)}
    st = changed - dyn
    return ("обидва" if dyn and st else "виконання" if dyn else "статично"), changed


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    rows = []
    tmp = Path(tempfile.mkdtemp(prefix="p64_"))
    # діяльність
    base, dk = act_oracle(P61 / "order_process_v2.act")
    src = (P61 / "order_process_v2.act").read_text(encoding="utf-8")
    for mid, cat, desc, f in ACT:
        p = tmp / f"{mid}.act"
        txt = f(src)
        assert txt != src, mid
        p.write_text(txt, encoding="utf-8")
        c, _ = act_oracle(p)
        how, ch = detect(base, c, dk)
        rows.append({"мутант": mid, "модель": "діяльність", "категорія": cat, "опис": desc, "виявлено": how,
                     "правила": sorted(ch)})
    # SSD і контракти
    d0 = tmp / "ssd0"
    shutil.copytree(P62, d0)
    base, dk = ssd_oracle(d0)
    for mid, cat, desc, (fname, f) in SSDM:
        d = tmp / mid
        shutil.copytree(P62, d)
        old = (d / fname).read_text(encoding="utf-8")
        new = f(old)
        assert new != old, mid
        (d / fname).write_text(new, encoding="utf-8")
        c, _ = ssd_oracle(d)
        how, ch = detect(base, c, dk)
        rows.append({"мутант": mid, "модель": "SSD і контракти", "категорія": cat, "опис": desc, "виявлено": how,
                     "правила": sorted(ch)})
    # автомат
    base, dk = hsm_oracle(P63 / "order_states_v6.puml")
    src = (P63 / "order_states_v6.puml").read_text(encoding="utf-8")
    for mid, cat, desc, f in SM:
        p = tmp / f"{mid}.puml"
        txt = f(src)
        assert txt != src, mid
        p.write_text(txt, encoding="utf-8")
        c, _ = hsm_oracle(p)
        how, ch = detect(base, c, dk)
        if "розбіжності" in ch:
            ch = (ch - {"розбіжності"}) | {"Д1:" + (c["розбіжності"] or "—")}
        rows.append({"мутант": mid, "модель": "автомат", "категорія": cat, "опис": desc, "виявлено": how,
                     "правила": sorted(ch)})
    print("Еталони: діяльність v2 — 0 зауважень; SSD і контракти v2 — 0 помилок, 2 попередження (СП10); "
          "автомат v6 — 0 зауважень, розбіжність з v5 лише в ш7")
    print(f"{'мутант':<6} {'модель':<16} {'кат.':<4} {'виявлено':<10} правила / опис")
    for r in rows:
        print(f"{r['мутант']:<6} {r['модель']:<16} {r['категорія']:<4} {r['виявлено']:<10} "
              f"{', '.join(r['правила']) or '—'} | {r['опис']}")
    killed = [r for r in rows if r["виявлено"] != "НІ"]
    print(f"\nВиявлено мутантів: {len(killed)} з {len(rows)}")
    for m in ("діяльність", "SSD і контракти", "автомат"):
        rs = [r for r in rows if r["модель"] == m]
        print(f"  {m}: {sum(r['виявлено'] != 'НІ' for r in rs)} з {len(rs)}; статично {sum(r['виявлено'] == 'статично' for r in rs)}, "
              f"лише виконанням {sum(r['виявлено'] == 'виконання' for r in rs)}, обома {sum(r['виявлено'] == 'обидва' for r in rs)}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(rows, ensure_ascii=False, indent=1),
                                                                encoding="utf-8")
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()

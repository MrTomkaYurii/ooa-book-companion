"""Завдання 6.4-3 і 6.4-4. Оракул дій для автомата, нові мутанти К4 і К5, нова мутаційна оцінка.

  python solutions/ch06/6.4/mutants_ext.py   (кілька хвилин)

Старі оракули — функції з chapters/ch06/code/p64-uk/mutate_behavior.py без змін. Нові:
  АД11  — ad11.py (завдання 1);
  СП11н — негативні сценарії з negative.py (завдання 2);
  ДІЇ   — послідовності назв дій на кожному зовнішньому кроці 9 сценаріїв порівняно з v5; мутант виявлено,
          якщо набір відмінностей змінився щодо набору, який дає еталон v6.
"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for p in (ROOT / "tools", ROOT / "chapters/ch06/code/p64-uk", HERE):
    sys.path.insert(0, str(p))
import ad11  # noqa: E402
import hsm_uk as hsm  # noqa: E402
import mutate_behavior as mb  # noqa: E402
import negative  # noqa: E402
from model_evolution_uk import parse_domain  # noqa: E402

V5 = ROOT / "chapters/ch05/code/p54-uk/order_states_v5.puml"
V6 = mb.P63 / "order_states_v6.puml"
STATUSES = set(parse_domain(mb.P62 / "domain_v5.puml")["enums"]["СтатусЗамовлення"])
SCENARIOS = sorted(mb.P63.glob("ш*.json"))


def action_trace(path, scenario):
    run = hsm.run_scenario(hsm.Machine(path), json.loads(scenario.read_text(encoding="utf-8")), STATUSES)
    return [(e["подія"], tuple(a.split("/", 1)[1] for a in e["дії"] if "/" in a and not a.startswith("перервано")))
            for e in run.events_log if e["джерело"] == "пул"]


def action_oracle(path):
    found = set()
    for scenario in SCENARIOS:
        for i, (a, b) in enumerate(zip(action_trace(V5, scenario), action_trace(path, scenario))):
            if a[1] != b[1]:
                found.add((scenario.stem, i, a[1], b[1]))
    return found


def replace(old, new):
    return lambda t: t.replace(old, new, 1)


NEW_ACT = [
    ("Д11", "К4", "дію «Позначити готовим» віднесено до доріжки курʼєра",
     lambda t: t.replace("а4, о3, ф1, а5, а6, о4", "а4, о3, ф1, а5, о4").replace("а9, о5,", "а6, а9, о5,")),
    ("Д12", "К5", "тайм-аут перестає діяти під час підтвердження платежу (а3 поза R1)",
     replace("область R1: а2, а3;", "область R1: а2;")),
]
NEW_SSD = [
    ("С11", "К4", "платіжПідтверджено надсилає клієнт, а не провайдер",
     ("ssd_uc2.puml", replace("П ->> С : платіжПідтверджено", "К ->> С : платіжПідтверджено"))),
    ("С12", "К5", "межа мінімальної суми: «>» замість «>=»",
     ("contracts_v2.ct", replace("->sum() >= продавець.мінімальнаСума", "->sum() > продавець.мінімальнаСума"))),
]
NEW_SM = [
    ("А11", "К4", "в «оплачено» повідомляють клієнта замість продавця",
     replace("state оплачено : entry / повідомитиПродавця", "state оплачено : entry / повідомитиКлієнта")),
    ("А12", "К5", "повторна пропозиція курʼєрові кожні 20 хв замість 2 хв", replace("after(2 хв)", "after(20 хв)")),
]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    tmp = Path(tempfile.mkdtemp(prefix="p64x_"))
    scenarios = negative.write_scenarios()
    rows = []

    def row(mid, cat, desc, old, new):
        rows.append((mid, cat, desc, old, new))

    # діяльність
    base = mb.act_oracle(mb.P61 / "order_process_v2.act")[0]
    source = (mb.P61 / "order_process_v2.act").read_text(encoding="utf-8")
    for mid, cat, desc, f in mb.ACT + NEW_ACT:
        path = tmp / f"{mid}.act"
        text = f(source)
        assert text != source, mid
        path.write_text(text, encoding="utf-8")
        new = ad11.check(path)
        row(mid, cat, desc, mb.act_oracle(path)[0] != base,
            ("АД11" if any("попередження" not in x for x in new) else "АД11 (попер.)") if new else "")
    # SSD і контракти
    clean = negative.variant(tmp, "clean")
    base = mb.ssd_oracle(clean)[0]
    base_new = set(x.replace(str(clean), "") for x in negative.oracle(negative.variant(tmp, "clean_neg"), scenarios))
    for mid, cat, desc, (name, f) in mb.SSDM + NEW_SSD:
        folder = negative.variant(tmp, mid, f, name)
        old = mb.ssd_oracle(folder)[0] != base
        folder2 = negative.variant(tmp, mid + "_neg", f, name)
        errors = set(x.replace(str(folder2), "") for x in negative.oracle(folder2, scenarios))
        added = [x for x in errors - base_new if "н1_" in x or "н2_" in x]
        row(mid, cat, desc, old, "негативні сценарії" if added else "")
    # автомат
    base = mb.hsm_oracle(V6)[0]
    base_actions = action_oracle(V6)
    source = V6.read_text(encoding="utf-8")
    for mid, cat, desc, f in mb.SM + NEW_SM:
        path = tmp / f"{mid}.puml"
        text = f(source)
        assert text != source, mid
        path.write_text(text, encoding="utf-8")
        row(mid, cat, desc, mb.hsm_oracle(path)[0] != base, "ДІЇ" if action_oracle(path) != base_actions else "")

    print(f"{'мутант':<6} {'кат.':<4} {'старі':<6} {'нові оракули':<20} опис")
    for mid, cat, desc, old, new in rows:
        print(f"{mid:<6} {cat:<4} {'так' if old else 'НІ':<6} {new or '—':<20} {desc}")
    added = {m[0] for m in NEW_ACT + NEW_SSD + NEW_SM}
    for label, subset in (("30 мутантів книги", [r for r in rows if r[0] not in added]),
                          ("6 нових", [r for r in rows if r[0] in added]), ("усі 36", rows)):
        n = len(subset)
        old = sum(r[3] for r in subset)
        strict = sum(r[3] or (bool(r[4]) and "попер" not in r[4]) for r in subset)
        print(f"{label}: старі оракули {old}/{n} = {old / n:.0%}; разом із новими {strict}/{n} = {strict / n:.0%} "
              "(попередження АД11 не враховано)")
    sm = [r for r in rows if r[0].startswith("А")]
    print(f"Оракул дій на мутантах автомата: спрацював на {sum(r[4] == 'ДІЇ' for r in sm)} з {len(sm)}; "
          f"додатково до старих: {[r[0] for r in sm if r[4] and not r[3]]}")
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()

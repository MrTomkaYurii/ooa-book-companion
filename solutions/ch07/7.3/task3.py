"""Завдання 7.3-3. Абстракція стану з ознакою «фактичний час раніше планового».

  python solutions/ch07/7.3/task3.py

Модель книги v7. Плановий час — час створення + 45 хв, годинник виконавця зсувається на 5 хв за крок.
Два пошуки: (а) лише системні операції; (б) додано подію середовища «минуло 60 хв».
Щоб подія часу не зникала як петля, в (б) абстрактний стан памʼятає, чи плановий час уже минув.
"""
import copy
import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "chapters/ch07/code/p73-uk"))
import model_validate as mv  # noqa: E402
from ocl_mini_uk import Ref  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
mv.OCL, mv.CT = mv.VERSIONS["v7"]
model, contracts, _ = mv.load()
cmap = {c.name: c for c in contracts}


def planned_and_actual(w):
    delivery = w.nav(Ref("з1"), "доставка", False)
    attrs = w.objs[delivery.oid]["attrs"]
    read = lambda name: attrs.get(name) and dt.datetime.fromisoformat(attrs[name]["значення"])
    return read("плановийЧас"), read("фактичнийЧас")


def abstract(w):
    key = mv.abstract(w)
    planned, actual = planned_and_actual(w)
    flag = None if actual is None else ("раніше планового" if actual < planned else "не раніше планового")
    return key[:3] + (flag,) + key[4:]


def explore(waiting):
    roots = []
    for method in ("картка", "готівка", "гаманець"):
        w = mv.World(model, copy.deepcopy(mv.SNAP0), mv.CLOCK0, 5)
        args = {"клієнт": Ref("к1"), "продавець": Ref("пр1"),
                "позиції": [{"товар": Ref("т1"), "кількість": 1}, {"товар": Ref("т2"), "кількість": 1}],
                "адреса": {"місто": "Київ", "вулиця": "Січових Стрільців", "будинок": "21"}, "спосібОплати": method}
        _, w2, _ = mv.step(w, cmap["оформитиЗамовлення"], args)
        oid = next(o for o in w2.objs if w2.objs[o]["cls"] == "Замовлення")
        if oid != "з1":
            w2.objs["з1"] = w2.objs.pop(oid)
            w2.links = {(i, "з1" if a == oid else a, "з1" if b == oid else b) for (i, a, b) in w2.links}
        roots.append(w2)

    def identity(w):
        planned, _ = planned_and_actual(w)
        return abstract(w) + ((w.clock >= planned,) if waiting else ())

    seen, queue, notes = {}, [], []
    for w in roots:
        seen[identity(w)] = w
        queue.append(w)
    while queue:
        w = queue.pop(0)
        successors = []
        for name, args in mv.calls(w):
            failed, w2, found = mv.step(w, cmap[name], args)
            if not failed:
                notes += found
                successors.append(w2)
        if waiting and w.clock < planned_and_actual(w)[0]:
            later = w.snapshot()
            later.clock += dt.timedelta(minutes=60)
            successors.append(later)
        for w2 in successors:
            if identity(w2) not in seen:
                seen[identity(w2)] = w2
                queue.append(w2)
    return {abstract(w) for w in seen.values()}, len(seen), notes


admissible = set()
for status in mv.STATUSES:
    for method in ("картка", "готівка"):
        for courier in (None, "кр1"):
            for actual in (None, "12:30", "13:30", "11:00"):
                for payments in mv.PAYMENTS:
                    snap = mv.order_snapshot(status, method, courier, actual, payments, "12:45")
                    if not mv.violations(model, snap):
                        flag = None if actual is None else ("раніше планового" if actual < "12:45" else "не раніше планового")
                        admissible.add((status, method, "кр" if courier else None, flag, payments))

fold = lambda states: {(s, "картка" if m == "гаманець" else m, c, f, p) for s, m, c, f, p in states}
print(f"допустимих абстрактних станів у просторі (з фактичним часом 12:30, 13:30, 11:00): {len(admissible)}")
for waiting, title in ((False, "(а) лише операції"), (True, "(б) операції й «минуло 60 хв»")):
    states, nodes, notes = explore(waiting)
    reach = fold(states)
    print(f"== {title}: абстрактних станів {len(states)} (вузлів пошуку {nodes}; після гаманець≡картка {len(reach)}); "
          f"зауважень {len(notes)}")
    print(f"   спільних із допустимими {len(reach & admissible)}; досяжні й недопустимі {len(reach - admissible)}; "
          f"допустимі й недосяжні {len(admissible - reach)}")
    for state in sorted(admissible - reach, key=str):
        print("      ", state)

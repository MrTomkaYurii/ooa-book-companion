"""Завдання 7.3-2. Простір і досяжність для двох замовлень зі спільними курʼєрами.

  python solutions/ch07/7.3/task2.py   (кілька хвилин)

Модель книги v7 (delivery_v7.ocl, contracts_v6.ct). Кроки виконує mv.step без змін. Обидва замовлення
мають однаковий кошик (225 грн) і оплату карткою або готівкою (гаманець еквівалентний картці).
Абстрактний стан замовлення тут містить, ЯКИЙ саме курʼєр призначений.
"""
import contextlib
import copy
import io
import itertools
import json
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P73 = ROOT / "chapters/ch07/code/p73-uk"
sys.path.insert(0, str(P73))
import model_validate as mv  # noqa: E402
from ocl_mini_uk import Ref  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
mv.OCL, mv.CT = mv.VERSIONS["v7"]
ORDERS = ("з1", "з2")
METHODS = ("картка", "готівка")


def abstract_order(w, oid):
    key = mv.abstract(w, oid)
    delivery = w.nav(Ref(oid), "доставка", False)
    courier = w.nav(delivery, "курʼєр", False) if delivery else None
    return key[:2] + (courier.oid if courier else None,) + key[3:]


def abstract(w):
    return tuple(abstract_order(w, o) for o in ORDERS if o in w.objs)


def calls_for(w, oid):
    view = SimpleNamespace(objs={"з1": w.objs[oid]})
    return [(name, {**args, "замовлення": Ref(oid)}) for name, args in mv.calls(view)]


def place(w, contract, method, oid):
    args = {"клієнт": Ref("к1"), "продавець": Ref("пр1"),
            "позиції": [{"товар": Ref("т1"), "кількість": 1}, {"товар": Ref("т2"), "кількість": 1}],
            "адреса": {"місто": "Київ", "вулиця": "Січових Стрільців", "будинок": "21"}, "спосібОплати": method}
    failed, w2, notes = mv.step(w, contract, args)
    assert not failed
    new = next(o for o in w2.objs if w2.objs[o]["cls"] == "Замовлення" and o not in w.objs)
    w2.objs[oid] = w2.objs.pop(new)
    w2.links = {(i, oid if a == new else a, oid if b == new else b) for (i, a, b) in w2.links}
    return w2, notes


def explore(model, contracts, orders):
    cmap = {c.name: c for c in contracts}
    queue, seen, depth = [], {}, {}
    edges, disabled, notes_all = 0, [], []
    for methods in itertools.product(METHODS, repeat=orders):
        w = mv.World(model, copy.deepcopy(mv.SNAP0), mv.CLOCK0, 5)
        for oid, method in zip(ORDERS, methods):
            w, notes = place(w, cmap["оформитиЗамовлення"], method, oid)
            notes_all += [("оформитиЗамовлення", n) for n in notes]
        key = abstract(w)
        seen[key], depth[key] = w, orders
        queue.append(w)
    position = 0
    while position < len(queue):
        w = queue[position]
        position += 1
        key = abstract(w)
        for oid in ORDERS[:orders]:
            for name, args in calls_for(w, oid):
                failed, w2, notes = mv.step(w, cmap[name], args)
                if failed:
                    disabled.append((name, tuple(failed), depth[key]))
                    continue
                edges += 1
                notes_all += [(name, n) for n in notes]
                after = abstract(w2)
                if after not in seen:
                    seen[after], depth[after] = w2, depth[key] + 1
                    queue.append(w2)
    return seen, edges, disabled, notes_all


def second(first, other):
    """Знімок із двома замовленнями: кожне задано абстрактним станом."""
    def make(state, courier):
        status, method, _, done, payments = state
        return mv.order_snapshot(status, method, courier, "12:30" if done else None, payments, "12:45")

    a, b = make(first, first[2]), make(other, other[2])
    rename = {"з1": "з2", "пз1": "пз3", "пз2": "пз4", "дос1": "дос2", "пл1": "пл3", "пл2": "пл4"}
    for oid, obj in b["обʼєкти"].items():
        if oid in rename:
            obj = copy.deepcopy(obj)
            if oid == "з1":
                obj.update(номер="З-0002", код={"значення": "7300"})
            a["обʼєкти"][rename[oid]] = obj
    for link in b["звʼязки"]:
        new = [rename.get(link[0], link[0]), link[1], rename.get(link[2], link[2])]
        if new != link and new not in a["звʼязки"]:
            a["звʼязки"].append(new)
    return a


def timed(function):
    start = time.perf_counter()
    result = function()
    return result, time.perf_counter() - start


model, contracts, _ = mv.load()
(one, edges1, off1, notes1), seconds1 = timed(lambda: explore(model, contracts, 1))
(two, edges2, off2, notes2), seconds2 = timed(lambda: explore(model, contracts, 2))
print("===== Досяжність")
for n, seen, edges, off, notes, seconds in ((1, one, edges1, off1, notes1, seconds1),
                                            (2, two, edges2, off2, notes2, seconds2)):
    print(f"замовлень {n}: станів {len(seen)}, увімкнених викликів {edges}, вимкнених {len(off)}, "
          f"зауважень {len(notes)}, час {seconds:.2f} с")
for n, off in ((1, off1), (2, off2)):
    only = sum(op == "прийнятиПризначення" and failed == ("П3_вільний",) for op, failed, _ in off)
    print(f"замовлень {n}: відмов прийнятиПризначення, де хибна ЛИШЕ П3_вільний: {only}")


def refusals(off):
    return {(op, failed[0]) for op, failed, _ in off if len(failed) == 1}


print(f"пар «операція, передумова» з тестом відмови: 1 замовлення — {len(refusals(off1))}, "
      f"2 замовлення — {len(refusals(off2))}; нові: {sorted(refusals(off2) - refusals(off1))}")

print("===== Простір пар")
singles = sorted({s[0] for s in one}, key=str)
(valid, total), seconds3 = timed(lambda: (
    {(a, b) for a, b in itertools.product(singles, repeat=2) if not mv.violations(model, second(a, b))},
    len(singles) ** 2))
print(f"пар із {len(singles)} досяжних одиночних станів: {total}; допустимих {len(valid)}; час {seconds3:.2f} с")
reach = set(two)
print(f"досяжних пар {len(reach)}; спільних {len(reach & valid)}; досяжні й недопустимі {len(reach - valid)}; "
      f"допустимі й недосяжні {len(valid - reach)}")
for pair in sorted(valid - reach, key=str)[:10]:
    print("   недосяжна:", pair)
for pair in sorted(reach - valid, key=str)[:5]:
    print("   недопустима:", pair, mv.violations(model, second(*pair)))
busy = [(a, b) for a, b in itertools.product(singles, repeat=2)
        if a[2] and a[2] == b[2] and not a[3] and not b[3]]
print(f"пар «обидві доставки активні з тим самим курʼєром»: {len(busy)}; з них допустимих "
      f"{sum(p in valid for p in busy)}, досяжних {sum(p in reach for p in busy)}")

print("===== Мутант «дубль номера»")
text = Path(mv.CT).read_text(encoding="utf-8")
old = "встановити з.номер := новийНомер()"
assert text.count(old) == 1
mutant = Path(tempfile.mkdtemp()) / "mutant.ct"
mutant.write_text(text.replace(old, "встановити з.номер := 'З-0001'"), encoding="utf-8")
book = mv.CT
mv.CT = mutant
model_m, contracts_m, _ = mv.load()
mv.CT = book
for n in (1, 2):
    (_, _, _, notes), seconds = timed(lambda: explore(model_m, contracts_m, n))
    kinds = sorted({note.split(" порушено")[0] for _, note in notes})
    print(f"замовлень {n}: зауважень {len(notes)} {kinds or '— мутант НЕ виявлено'}; час {seconds:.2f} с")

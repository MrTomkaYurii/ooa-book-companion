"""Підрозділ 7.3. Валідація моделі аналізу: простір знімків, досяжність за контрактами, генерація перевірок.

  python -I chapters/ch07/code/p73-uk/model_validate.py space   [--json out.json]
  python -I chapters/ch07/code/p73-uk/model_validate.py explore [--json out.json]
  python -I chapters/ch07/code/p73-uk/model_validate.py gen     <out_dir>

space   — генератор знімків агрегату «Замовлення» в обмеженому просторі (статус × спосіб оплати × курʼєр ×
          фактичний час × платежі × плановий час) і точкові збурення базового знімка. Для кожного знімка
          обчислюються порушені інваріанти й кратності. Звідси: несуперечність (свідки — допустимі знімки
          для кожного статусу) і незалежність (для кожного інваріанта — знімок, що порушує лише його).
explore — пошук у ширину станів, досяжних з початкового знімка викликами системних операцій за контрактами
          (передумови, ефект, постумови, інваріанти, рамка). Абстрактний стан — (статус, спосіб, курʼєр,
          фактичний час, платежі). Порівнюється з допустимими станами простору і з переходами автомата.
gen     — генерація перевірок: сценарії-тести Gherkin для кожного досяжного переходу, тести відмови для
          кожного вимкненого виклику з назвою хибної передумови, негативні знімки для кожного інваріанта.
Модель, обмеження й контракти — кінцеві версії підрозділу 7.2 (ch07/code/p72-uk).
"""
import collections
import copy
import datetime as dt
import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
from model_evolution_uk import parse_domain, parse_sm  # noqa: E402
from ocl_mini_uk import Evaluator, OclError, Ref  # noqa: E402
from ssd_check_uk import (Model, World, check_invariants, check_multiplicities, frame_violations,  # noqa: E402
                       load_ocl, parse_contracts, run_effect)

P72 = ROOT / "chapters/ch07/code/p72-uk"
P73 = Path(__file__).resolve().parent
VERSIONS = {"v6": (P72 / "delivery_v6.ocl", P72 / "contracts_v5.ct"), "v7": (P73 / "delivery_v7.ocl", P73 / "contracts_v6.ct")}
DOMAIN = P72 / "domain_v6.puml"
OCL, CT = VERSIONS["v6"]
SM = ROOT / "chapters/ch05/code/p54-uk/order_states_v5.puml"
SNAP0 = json.loads((P72 / "snapshot_typed.json").read_text(encoding="utf-8"))
STATUSES = ["створено", "оплачено", "готується", "готово", "переданоКурʼєру", "доставлено", "скасовано"]
CLOCK0 = "2026-11-28T12:00"


def load():
    dom = parse_domain(str(DOMAIN))
    roles, contracts, _ = parse_contracts(str(CT))
    model = Model(dom, roles)
    load_ocl(str(OCL), model)
    return model, contracts, parse_sm(str(SM))


def money(x, cur="UAH"):
    return {"сума": x, "валюта": cur}


def t(s):
    return {"значення": f"2026-11-28T{s}"}


PAYMENTS = {  # шаблони платежів замовлення на 225 грн
    "немає": [],
    "оплата": [("оплата", 225, "UAH")],
    "часткова": [("оплата", 100, "UAH")],
    "оплата+повернення": [("оплата", 225, "UAH"), ("повернення", 225, "UAH")],
    "оплата EUR": [("оплата", 225, "EUR")],
    "лише повернення": [("повернення", 225, "UAH")],
}


def order_snapshot(status, method, courier, actual, payments, planned, extra=None):
    """Знімок: каталог і курʼєри з початкового знімка + одне замовлення з двома позиціями (225 грн)."""
    s = copy.deepcopy(SNAP0)
    o, links = s["обʼєкти"], s["звʼязки"]
    o["з1"] = {"клас": "Замовлення", "код": {"значення": "6200"}, "номер": "З-0001", "часСтворення": t("12:00"),
               "спосібОплати": method, "статус": status}
    o["пз1"] = {"клас": "ПозиціяЗамовлення", "кількість": 1, "ціна": money(180)}
    o["пз2"] = {"клас": "ПозиціяЗамовлення", "кількість": 1, "ціна": money(45)}
    o["дос1"] = {"клас": "Доставка", "адреса": {"місто": "Київ", "вулиця": "Січових Стрільців", "будинок": "21"},
                 "плановийЧас": t(planned)}
    if actual:
        o["дос1"]["фактичнийЧас"] = t(actual)
    links += [["з1", "клієнт", "к1"], ["з1", "продавець", "пр1"], ["з1", "позиції", "пз1"], ["з1", "позиції", "пз2"],
              ["пз1", "товар", "т1"], ["пз2", "товар", "т2"], ["з1", "доставка", "дос1"]]
    if courier:
        links.append(["дос1", "курʼєр", courier])
    for i, (kind, amount, cur) in enumerate(PAYMENTS[payments], 1):
        o[f"пл{i}"] = {"клас": "Платіж", "вид": kind, "сума": money(amount, cur), "час": t("12:10")}
        links.append(["з1", "платежі", f"пл{i}"])
    if extra:
        extra(o, links)
    return s


def violations(model, snap):
    w = World(model, snap, CLOCK0, 5)
    out = set()
    for x in check_invariants(w):
        out.add(x.split(" ")[0])
    for x in check_multiplicities(w):
        out.add("кратність")
    return out


# ------------------------------------------------------------------------------------------- space
DIMS = {"статус": STATUSES, "спосіб": ["картка", "готівка"], "курʼєр": [None, "кр1"],
        "фактичнийЧас": [None, "13:30", "11:00"], "платежі": list(PAYMENTS), "плановийЧас": ["12:45", "11:30"]}


def second_order(number, code):
    def f(o, links):
        o["з2"] = {"клас": "Замовлення", "код": {"значення": code}, "номер": number, "часСтворення": t("12:05"),
                   "спосібОплати": "готівка", "статус": "створено"}
        o["пз3"] = {"клас": "ПозиціяЗамовлення", "кількість": 1, "ціна": money(420)}
        o["дос2"] = {"клас": "Доставка", "адреса": {"місто": "Київ", "вулиця": "Хрещатик", "будинок": "1"},
                     "плановийЧас": t("12:50")}
        links += [["з2", "клієнт", "к1"], ["з2", "продавець", "пр2"], ["з2", "позиції", "пз3"],
                  ["пз3", "товар", "т3"], ["з2", "доставка", "дос2"]]
    return f


def busy_courier(o, links):
    o["дос9"] = {"клас": "Доставка", "адреса": {"місто": "Київ", "вулиця": "Інша", "будинок": "2"},
                 "плановийЧас": t("12:50")}
    o["з9"] = {"клас": "Замовлення", "код": {"значення": "7100"}, "номер": "З-0009", "часСтворення": t("12:01"),
               "спосібОплати": "готівка", "статус": "готується"}
    o["пз9"] = {"клас": "ПозиціяЗамовлення", "кількість": 1, "ціна": money(420)}
    links += [["з9", "клієнт", "к1"], ["з9", "продавець", "пр2"], ["з9", "позиції", "пз9"], ["пз9", "товар", "т3"],
              ["з9", "доставка", "дос9"], ["дос9", "курʼєр", "кр1"]]


def set_attr(oid, attr, val):
    def f(o, links):
        o[oid][attr] = val
    return f


def drop_items(o, links):
    links[:] = [ln for ln in links if not (ln[0] == "з1" and ln[1] == "позиції")]
    for k in ("пз1", "пз2"):
        o.pop(k)
    links[:] = [ln for ln in links if ln[0] not in ("пз1", "пз2")]


def both(*fs):
    def f(o, links):
        for g in fs:
            g(o, links)
    return f


def drop_delivery(o, links):
    links[:] = [ln for ln in links if not (ln[0] == "з1" and ln[1] == "доставка")]
    o.pop("дос1")
    links[:] = [ln for ln in links if ln[0] != "дос1"]


BASE = dict(статус="готується", спосіб="готівка", курʼєр="кр1", фактичнийЧас=None, платежі="немає",
            плановийЧас="12:45")
PAID = dict(статус="оплачено", спосіб="картка", курʼєр=None, фактичнийЧас=None, платежі="оплата", плановийЧас="12:45")
PERTURB = {  # точкові збурення допустимого базового знімка (статус «готується», готівка, курʼєр кр1)
    "позицій немає": drop_items,
    "доставки немає": drop_delivery,
    "кількість 0 (друга позиція), перша ×2": both(set_attr("пз1", "кількість", 2), set_attr("пз2", "кількість", 0)),
    "ціна −1 (друга позиція), перша ×2": both(set_attr("пз1", "кількість", 2), set_attr("пз2", "ціна", money(-1))),
    "платіж датовано 11:00 (оплачене замовлення)": (PAID, set_attr("пл1", "час", t("11:00"))),
    "ціна 10 (сума < мінімальної)": lambda o, ln: (o["пз1"].update(ціна=money(10)), o["пз2"].update(ціна=money(5))),
    "ціна позиції в EUR": set_attr("пз2", "ціна", money(45, "EUR")),
    "код «62a0»": set_attr("з1", "код", {"значення": "62a0"}),
    "друге замовлення з тим самим номером": second_order("З-0001", "7300"),
    "друге замовлення з тим самим кодом": second_order("З-0002", "6200"),
    "курʼєр має ще одну незавершену доставку": busy_courier,
}


def cmd_space(js):
    model, _, _ = load()
    rows = []
    for combo in itertools.product(*DIMS.values()):
        p = dict(zip(DIMS, combo))
        v = violations(model, order_snapshot(p["статус"], p["спосіб"], p["курʼєр"], p["фактичнийЧас"],
                                             p["платежі"], p["плановийЧас"]))
        rows.append({**p, "порушено": sorted(v)})
    base = BASE
    pert = []
    for name, f in PERTURB.items():
        b, f = f if isinstance(f, tuple) else (base, f)
        v = violations(model, order_snapshot(*b.values(), extra=f))
        pert.append({"збурення": name, "порушено": sorted(v)})
    invs = [n for _, n, _, _ in model.invs] + ["кратність"]
    valid = [r for r in rows if not r["порушено"]]
    print(f"Простір: {len(rows)} знімків ({' × '.join(str(len(v)) for v in DIMS.values())}); "
          f"допустимих {len(valid)} ({100 * len(valid) / len(rows):.1f} %)")
    print("\nНесуперечність — допустимі знімки за статусом:")
    for s in STATUSES:
        vs = [r for r in valid if r["статус"] == s]
        ex = vs[0] if vs else None
        print(f"  {s:16} {len(vs):4}" + (f"   свідок: {ex['спосіб']}, курʼєр {ex['курʼєр'] or '—'}, "
                                         f"фактЧас {ex['фактичнийЧас'] or '—'}, платежі «{ex['платежі']}»" if ex else
                                         "   НЕМАЄ СВІДКА"))
    print("\nНезалежність — знімки, що порушують лише цей інваріант (простір + збурення):")
    alone = collections.Counter()
    for r in rows + pert:
        if len(r["порушено"]) == 1:
            alone[r["порушено"][0]] += 1
    viol_any = collections.Counter(x for r in rows + pert for x in r["порушено"])
    for n in invs:
        print(f"  {n:34} порушують {viol_any[n]:4}; лише його {alone[n]:4}"
              + ("" if alone[n] else ("   ← не порушується" if not viol_any[n] else "   ← НЕ НЕЗАЛЕЖНИЙ у просторі")))
    print("\nТочкові збурення базового знімка:")
    for r in pert:
        print(f"  {r['збурення']:42} → {', '.join(r['порушено']) or 'нічого не порушено'}")
    if js:
        Path(js).write_text(json.dumps({"простір": rows, "збурення": pert, "інваріанти": invs}, ensure_ascii=False,
                                       indent=0), encoding="utf-8")


# ------------------------------------------------------------------------------------------- explore
def abstract(w, oid="з1"):
    if oid not in w.objs:
        return None
    a = w.objs[oid]["attrs"]
    r = Ref(oid)
    d = w.nav(r, "доставка", False)
    pays = sorted(((w.objs[p.oid]["attrs"]["вид"], w.objs[p.oid]["attrs"]["сума"]["сума"]) for p in w.nav(r, "платежі", False)))
    pat = {(): "немає", (("оплата", 225),): "оплата", (("оплата", 225), ("повернення", 225)): "оплата+повернення"}
    return (a.get("статус"), a.get("спосібОплати"), "кр" if d and w.nav(d, "курʼєр", False) else None,
            "є" if d and w.objs[d.oid]["attrs"].get("фактичнийЧас") else None, pat.get(tuple(pays), str(pays)))


def calls(w):
    """Кандидати викликів для замовлення з1 (аргументи — з поточного стану)."""
    z = Ref("з1")
    code = w.objs["з1"]["attrs"]["код"]["значення"]
    out = [("оплатитиЗамовлення", {"замовлення": z}), ("платіжПідтверджено", {"замовлення": z, "сума": 225}),
           ("платіжПідтверджено", {"замовлення": z, "сума": 100}),
           ("підтвердитиДоставку", {"замовлення": z, "код": "0000"}),
           ("платіжВідхилено", {"замовлення": z, "причина": "відмова банку"}),
           ("платіжВідхилено", {"замовлення": z, "причина": ""}),
           ("скасуватиОператором", {"замовлення": z, "причина": ""}),
           ("скасуватиНеоплачене", {"замовлення": z}), ("прийнятиЗамовлення", {"замовлення": z}),
           ("позначитиГотовим", {"замовлення": z}), ("підтвердитиДоставку", {"замовлення": z, "код": code}),
           ("скасуватиЗамовлення", {"замовлення": z}), ("скасуватиОператором", {"замовлення": z, "причина": "стоп-лист"})]
    for k in ("кр1", "кр2"):
        out += [("прийнятиПризначення", {"замовлення": z, "курʼєр": Ref(k)}),
                ("відхилитиПризначення", {"замовлення": z, "курʼєр": Ref(k)}),
                ("забратиЗамовлення", {"замовлення": z, "курʼєр": Ref(k), "код": code}),
                ("забратиЗамовлення", {"замовлення": z, "курʼєр": Ref(k), "код": "0000"})]
    return out


def step(w, c, args):
    """Виконати виклик: (хибні передумови, новий світ, зауваження)."""
    ev = Evaluator(w)
    env = dict(args)
    failed = [pn for pn, ast, _, _ in c.pre if not ev.ev(ast, env)]
    if failed:
        return failed, None, []
    w2 = w.snapshot()
    w2.pre = w2.snapshot()
    w2.new = set()
    notes = []
    try:
        run_effect(w2, c.effect, env, [])
    except OclError as e:
        return [], None, [f"ефект: {e}"]
    for pn in list(args):
        env[pn + "@pre"] = env[pn]
    ev2 = Evaluator(w2)
    notes += [f"постумова {pn}" for pn, ast, _, _ in c.post if not ev2.ev(ast, env)]
    notes += check_invariants(w2) + check_multiplicities(w2)
    if c.changes and c.changes != "немає":
        notes += [f"рамка: {x}" for x in frame_violations(w2, {s.strip() for s in c.changes.split(",")})]
    elif c.changes == "немає" and (w2.objs != w2.pre.objs or w2.links != w2.pre.links):
        notes.append("зміни: немає — але стан змінився")
    w2.pre = None
    w2.clock += dt.timedelta(minutes=5)
    return [], w2, notes


def explore(model, contracts):
    cmap = {c.name: c for c in contracts}
    roots = []
    for method in ("картка", "готівка", "гаманець"):
        w = World(model, copy.deepcopy(SNAP0), CLOCK0, 5)
        c = cmap["оформитиЗамовлення"]
        args = {"клієнт": Ref("к1"), "продавець": Ref("пр1"), "позиції": [{"товар": Ref("т1"), "кількість": 1},
                {"товар": Ref("т2"), "кількість": 1}], "адреса": {"місто": "Київ", "вулиця": "Січових Стрільців",
                                                                    "будинок": "21"}, "спосібОплати": method}
        _, w2, notes = step(w, c, args)
        oid = next(o for o in w2.objs if w2.objs[o]["cls"] == "Замовлення")
        if oid != "з1":                       # перейменувати для однаковості
            w2.objs["з1"] = w2.objs.pop(oid)
            w2.links = {(i, "з1" if a == oid else a, "з1" if b == oid else b) for (i, a, b) in w2.links}
        roots.append((w2, [("оформитиЗамовлення", {"спосібОплати": method})]))
    seen, queue, edges, disabled, notes_all = {}, [], [], [], []
    paths = {}
    for w, pth in roots:
        k = abstract(w)
        if k not in seen:
            seen[k] = w
            paths[k] = pth
            queue.append(w)
    while queue:
        w = queue.pop(0)
        k = abstract(w)
        for name, args in calls(w):
            failed, w2, notes = step(w, cmap[name], args)
            argtxt = ", ".join(f"{a}={v.oid if isinstance(v, Ref) else v}" for a, v in args.items() if a != "замовлення")
            ser = {a: ("@" + v.oid if isinstance(v, Ref) else v) for a, v in args.items()}
            if failed:
                disabled.append({"стан": k, "операція": name, "аргументи": argtxt, "хибні": failed,
                                 "шлях": paths[k], "виклик": [name, ser]})
                continue
            k2 = abstract(w2)
            edges.append({"зі": k, "операція": name, "аргументи": argtxt, "до": k2, "зауваження": notes,
                          "шлях": paths[k], "виклик": [name, ser]})
            notes_all += notes
            if k2 not in seen:
                seen[k2] = w2
                paths[k2] = paths[k] + [(name, ser)]
                queue.append(w2)
    return seen, edges, disabled, notes_all


def deser(args):
    return {a: (Ref(v[1:]) if isinstance(v, str) and v.startswith("@") else v) for a, v in args.items()}


def replay(model, contracts, path):
    """Відтворити стан за шляхом викликів від початкового знімка (для згенерованих тестів)."""
    cmap = {c.name: c for c in contracts}
    w = World(model, copy.deepcopy(SNAP0), CLOCK0, 5)
    for i, (name, args) in enumerate(path):
        if i == 0:
            args = {"клієнт": "@к1", "продавець": "@пр1", "позиції": [{"товар": Ref("т1"), "кількість": 1},
                    {"товар": Ref("т2"), "кількість": 1}], "адреса": {"місто": "Київ", "вулиця": "Січових Стрільців",
                                                                        "будинок": "21"}, **args}
        failed, w2, notes = step(w, cmap[name], deser(args))
        if failed or notes:
            raise AssertionError(f"крок {i + 1} {name}: {failed or notes}")
        if i == 0:
            oid = next(o for o in w2.objs if w2.objs[o]["cls"] == "Замовлення")
            if oid != "з1":
                w2.objs["з1"] = w2.objs.pop(oid)
                w2.links = {(j, "з1" if a == oid else a, "з1" if b == oid else b) for (j, a, b) in w2.links}
        w = w2
    return w


def cmd_explore(js):
    model, contracts, sm = load()
    seen, edges, disabled, notes = explore(model, contracts)
    print(f"Досяжних абстрактних станів: {len(seen)}; переходів (увімкнених викликів): {len(edges)}; "
          f"вимкнених викликів: {len(disabled)}; зауважень під час виконання: {len(notes)}")
    by_status = collections.Counter(k[0] for k in seen)
    print("Стани за статусом: " + ", ".join(f"{s} {by_status[s]}" for s in STATUSES))
    ops_used = collections.Counter(e["операція"] for e in edges)
    print("Увімкнені операції: " + ", ".join(f"{o} {n}" for o, n in sorted(ops_used.items())))
    never = sorted({c.name for c in contracts} - set(ops_used) - {"оформитиЗамовлення"})
    print("Жодного разу не увімкнені: " + (", ".join(never) or "немає"))
    # переходи автомата
    moves = {(e["зі"][0], e["до"][0]) for e in edges if e["зі"][0] != e["до"][0]} | {("[*]", "створено")}
    sm_moves = {(x["src"], x["dst"]) for x in sm["transitions"]}
    print(f"\nПереходи автомата: {len(sm_moves)}; покриті досяжними викликами: {len(sm_moves & moves)}")
    for s, d in sorted(sm_moves - moves):
        print(f"  не покрито: {s} → {d}")
    for s, d in sorted(moves - sm_moves):
        print(f"  поза автоматом: {s} → {d}")
    # покриття передумов
    only = collections.Counter((d["операція"], d["хибні"][0]) for d in disabled if len(d["хибні"]) == 1)
    anyf = collections.Counter((d["операція"], p) for d in disabled for p in d["хибні"])
    print("\nПокриття передумов (хибна в досяжному стані: усього / як єдина причина відмови):")
    for c in contracts:
        if c.name == "оформитиЗамовлення":
            continue
        for pn, *_ in c.pre:
            k = (c.name, pn)
            print(f"  {c.name}.{pn}: {anyf.get(k, 0)} / {only.get(k, 0)}"
                  + ("   ← ніколи не єдина причина" if not only.get(k) else ""))
    # увімкнені виклики, що не змінюють статусу (кандидати слабких передумов)
    idle = collections.Counter((e["операція"], e["зі"][0]) for e in edges if e["зі"] == e["до"])
    print("\nУвімкнені виклики без зміни абстрактного стану (операція, статус: кількість):")
    for (o, st), n in sorted(idle.items()):
        print(f"  {o:22} {st:16} {n}")
    # порівняння з простором допустимих знімків
    sp = Path(__file__).with_name(f"space_{'v7' if OCL == VERSIONS['v7'][0] else 'v6'}.json")
    if sp.exists():
        rows = json.loads(sp.read_text(encoding="utf-8"))["простір"]
        valid = {(r["статус"], r["спосіб"], "кр" if r["курʼєр"] else None, "є" if r["фактичнийЧас"] else None,
                  r["платежі"]) for r in rows if not r["порушено"] and r["плановийЧас"] == "12:45"}
        reach = {(k[0], "картка" if k[1] == "гаманець" else k[1], k[2], k[3], k[4]) for k in seen}
        print(f"\nДопустимі знімки простору: {len(valid)}; досяжні стани (гаманець ≡ картка): {len(reach)}; "
              f"спільні: {len(valid & reach)}")
        print("Досяжні, але недопустимі: " + (", ".join(map(str, sorted(reach - valid, key=str))) or "немає"))
        print("Допустимі, але недосяжні:")
        for k in sorted(valid - reach, key=lambda k: (STATUSES.index(k[0]), str(k))):
            print(f"  {k}")
    if js:
        Path(js).write_text(json.dumps({"стани": [list(k) for k in seen], "переходи": edges, "вимкнені": disabled,
                                        "зауваження": notes}, ensure_ascii=False, indent=0, default=str),
                            encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1]
    if "--ver" in sys.argv:
        OCL, CT = VERSIONS[sys.argv[sys.argv.index("--ver") + 1]]
    js = sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None
    {"space": cmd_space, "explore": cmd_explore}[cmd](js)

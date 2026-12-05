"""Підрозділ 8.2. Виконання 94 перевірок, згенерованих з моделі аналізу (підрозділ 7.3), на коді delivery.py.

  python -I chapters/ch08/code/p82-uk/run_cases.py [--post] [--inv] [-v]

Переходи (47) і відмови (24): шлях системних операцій від початкового каталогу через контролери; перевіряється
абстрактний стан (статус, спосіб оплати, курʼєр, фактичний час, платежі) і імена хибних передумов.
Негативні знімки (23): обʼєкти будуються зі знімка 7.3 в обхід операцій; перевіряється, що checks.інваріанти
повертає саме очікуване імʼя. Оракул тестів — модель аналізу; код її не знає.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "chapters/ch07/code/p73-uk"))
CASES = json.loads((ROOT / "chapters/ch07/code/p73-uk/generated/cases.json").read_text(encoding="utf-8"))["тести"]
ADDRESS = {"місто": "Київ", "вулиця": "Січових Стрільців", "будинок": "21"}


def catalog(m):
    uah = lambda x: m.Гроші(x, "UAH")  # noqa: E731
    пр1 = m.Продавець("Піцерія «Тераса»", uah(200))
    пр2 = m.Продавець("Суші «Хвиля»", uah(300))
    т = {"т1": m.Товар("Піца «Маргарита»", uah(180), пр1), "т2": m.Товар("Лимонад", uah(45), пр1),
         "т3": m.Товар("Сет «Філадельфія»", uah(420), пр2)}
    пр1.товари += [т["т1"], т["т2"]]
    пр2.товари += [т["т3"]]
    obj = {"к1": m.Клієнт("Олена"), "пр1": пр1, "пр2": пр2, **т, "кр1": m.Курʼєр("Андрій"), "кр2": m.Курʼєр("Ірина")}
    return obj


def abstract(з):
    pays = sorted((п.вид.value, п.сума.сума) for п in з.платежі)
    pat = {(): "немає", (("оплата", 225),): "оплата", (("оплата", 225), ("повернення", 225)): "оплата+повернення"}
    return [з.статус.value, з.спосіб_оплати.value, "кр" if з.доставка.курʼєр else None,
            "є" if з.доставка.фактичний_час else None, pat.get(tuple(pays), str(pays))]


def call(m, с, obj, name, args):
    a = {k: (obj[v[1:]] if isinstance(v, str) and v.startswith("@") else v) for k, v in args.items()}
    if name == "оформитиЗамовлення":
        поз = [(obj["т1"], 1), (obj["т2"], 1)]
        з = с.виконати(с.оформлення.оформити_замовлення, obj["к1"], obj["пр1"], поз, m.Адреса(**ADDRESS),
                       m.Спосіб(a.get("спосібОплати", "картка")))
        obj["з1"] = з
        return
    з = a["замовлення"]
    table = {"оплатитиЗамовлення": (с.оформлення.оплатити_замовлення, ()),
             "платіжПідтверджено": (с.оплата.платіж_підтверджено, ("сума",)),
             "платіжВідхилено": (с.оплата.платіж_відхилено, ("причина",)),
             "скасуватиНеоплачене": (с.оплата.скасувати_неоплачене, ()),
             "прийнятиЗамовлення": (с.кухня.прийняти_замовлення, ()),
             "позначитиГотовим": (с.кухня.позначити_готовим, ()),
             "прийнятиПризначення": (с.доставка.прийняти_призначення, ("курʼєр",)),
             "відхилитиПризначення": (с.доставка.відхилити_призначення, ("курʼєр",)),
             "забратиЗамовлення": (с.доставка.забрати_замовлення, ("курʼєр", "код")),
             "підтвердитиДоставку": (с.доставка.підтвердити_доставку, ("код",)),
             "скасуватиЗамовлення": (с.скасування.скасувати_замовлення, ()),
             "скасуватиОператором": (с.скасування.скасувати_оператором, ("причина",))}
    f, params = table[name]
    с.виконати(f, з, *[a[p] for p in params])


def from_snapshot(m, snap):
    """Обʼєкти коду зі знімка підрозділу 7.3 (в обхід операцій) — для негативних перевірок інваріантів."""
    o, links = snap["обʼєкти"], snap["звʼязки"]
    made = {}
    for oid, a in o.items():
        cls = a["клас"]
        if cls == "Продавець":
            made[oid] = m.Продавець(a["назва"], m.Гроші(**a["мінімальнаСума"]))
        elif cls == "Товар":
            made[oid] = m.Товар(a["назва"], m.Гроші(**a["ціна"]))
        elif cls == "Клієнт":
            made[oid] = m.Клієнт(a["імʼя"])
        elif cls == "Курʼєр":
            made[oid] = m.Курʼєр(a["імʼя"])
        elif cls == "ПозиціяЗамовлення":
            made[oid] = m.ПозиціяЗамовлення(None, a["кількість"], m.Гроші(**a["ціна"]))
        elif cls == "Доставка":
            made[oid] = m.Доставка(m.Адреса(**a["адреса"]), a["плановийЧас"]["значення"],
                                   фактичний_час=(a.get("фактичнийЧас") or {}).get("значення"))
        elif cls == "Платіж":
            made[oid] = m.Платіж(m.Вид(a["вид"]), m.Гроші(**a["сума"]), a["час"]["значення"])
        elif cls == "Замовлення":
            з = object.__new__(m.Замовлення)
            з.номер, з.код = a["номер"], a["код"]["значення"]
            з.час_створення = a["часСтворення"]["значення"]
            з.статус, з.спосіб_оплати = m.Статус(a["статус"]), m.Спосіб(a["спосібОплати"])
            з.позиції, з.платежі, з.доставка, з.клієнт, з.продавець = [], [], None, None, None
            made[oid] = з
    for a, role, b in links:
        x, y = made[a], made[b]
        if role == "позиції":
            x.позиції.append(y)
        elif role == "платежі":
            x.платежі.append(y)
        elif role == "доставка":
            x.доставка = y
        elif role == "клієнт":
            x.клієнт = y
        elif role == "продавець" and isinstance(x, m.Замовлення):
            x.продавець = y
        elif role == "товар":
            x.товар = y
        elif role == "курʼєр":
            x.курʼєр = y
            y.доставки.append(x)
    zs = [v for v in made.values() if isinstance(v, m.Замовлення)]
    ks = [v for v in made.values() if isinstance(v, m.Курʼєр)]
    return zs, ks


def run_case(m, checks, c):
    """True — перевірку пройдено; False — не пройдено (вада виявлена)."""
    try:
        if c["вид"] == "порушення":
            import model_validate as mv
            k = c["знімок"]
            if "статус" in k:
                snap = mv.order_snapshot(k["статус"], k["спосіб"], k["курʼєр"], k["фактичнийЧас"], k["платежі"],
                                         k["плановийЧас"])
            else:
                pert = mv.PERTURB[k["збурення"]]
                base, f = pert if isinstance(pert, tuple) else (mv.BASE, pert)
                snap = mv.order_snapshot(*base.values(), extra=f)
            zs, ks = from_snapshot(m, snap)
            return checks.інваріанти(zs, ks) == [c["очікування"]["порушено"]]
        obj = catalog(m)
        с = m.Система([obj["кр1"], obj["кр2"]])
        for name, args in c["шлях"]:
            call(m, с, obj, name, args)
        if abstract(obj["з1"]) != c["зі"]:
            return False
        name, args = c["виклик"]
        if c["вид"] == "відмова":
            try:
                call(m, с, obj, name, args)
            except m.ВідмоваОперації as e:
                return e.names == [c["очікування"]["відмова"]]
            return False
        call(m, с, obj, name, args)
        return abstract(obj["з1"]) == c["очікування"]["стан"]
    except Exception:                       # збій, порушення постумови чи інваріанта — виявлення
        return False


def run_all(m, checks, cases=CASES):
    return [c for c in cases if not run_case(m, checks, c)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    import checks
    import delivery
    checks.POST, checks.INV = "--post" in sys.argv, "--inv" in sys.argv
    failed = run_all(delivery, checks)
    kinds = {}
    for c in CASES:
        kinds.setdefault(c["вид"], [0, 0])[0] += 1
    for c in failed:
        kinds[c["вид"]][1] += 1
    print(f"Перевірок: {len(CASES)}; не пройдено: {len(failed)} (постумови {'так' if checks.POST else 'ні'}, "
          f"інваріанти {'так' if checks.INV else 'ні'})")
    for k, (n, f) in kinds.items():
        print(f"  {k}: {n - f}/{n}")
    if "-v" in sys.argv:
        for c in failed:
            print("  НЕ ПРОЙДЕНО:", json.dumps(c, ensure_ascii=False)[:200])


if __name__ == "__main__":
    main()

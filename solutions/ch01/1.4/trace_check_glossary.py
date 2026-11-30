"""Завдання 1.4-6. trace_check.py з глосарієм відповідностей (помилка Р6 «неявне перейменування», табл. 1.31).

  python solutions/ch01/1.4/trace_check_glossary.py <аналіз.puml> <проєкт.puml> <код.py> [--glossary глосарій.csv]

Глосарій — CSV (розділювач «;», рядки з # — коментарі):
  аналіз;реалізація;обґрунтування
  Гроші.сума;Гроші.копійки;сума зберігається в копійках
  Оплата.спосіб;<підкласи>ОплатаКарткою|ОплатаГотівкою;атрибут-перелік → узагальнення
  Курʼєр;<ідентифікатор>Замовлення.курʼєр_ід;поняття поза агрегатом — за ідентифікатором
Види реалізації: Клас.член (перейменування), <підкласи>A|B, <ідентифікатор>Клас.поле, <поза межами>.
Задокументована відповідність не вважається розривом, але ПЕРЕВІРЯЄТЬСЯ: якщо ціль глосарію відсутня
в проєкті або в коді, рядок глосарію позначається як застарілий і рахується розривом.
Без --glossary вивід збігається з tools/trace_check.py (окрім виправленого друку імен у п. 2).
"""
import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
from trace_check import н, parse_code, parse_puml  # noqa: E402


def прочитати_глосарій(шлях):
    if not шлях:
        return {}
    рядки = [р for р in Path(шлях).read_text(encoding="utf-8").splitlines() if р.strip() and not р.startswith("#")]
    return {н(р["аналіз"]): (р["аналіз"], р["реалізація"].strip(), р.get("обґрунтування", "").strip())
            for р in csv.DictReader(рядки, delimiter=";")}


def ціль_існує(ціль, pr, код):
    """Чи є ціль глосарію і в проєкті, і в коді. Повертає (так/ні, пояснення)."""
    пр_н, код_н = {н(k): k for k in pr}, {н(k): k for k in код}

    def член(клас, імʼя):
        p, k = пр_н.get(н(клас)), код_н.get(н(клас))
        в_пр = bool(p) and н(імʼя) in {н(m[1]) for m in pr[p]["members"]}
        в_код = bool(k) and н(імʼя) in {н(x) for x in код[k]["attrs"] | код[k]["ops"]}
        return в_пр and в_код, f"{клас}.{імʼя} [проєкт {'+' if в_пр else '−'}, код {'+' if в_код else '−'}]"

    if ціль.startswith("<поза межами>"):
        return True, "поза межами прецедента"
    if ціль.startswith("<підкласи>"):
        класи = ціль.removeprefix("<підкласи>").split("|")
        є = [к for к in класи if н(к) in пр_н and н(к) in код_н]
        return len(є) == len(класи), "підкласи " + ", ".join(f"{к}{'' if к in є else ' (−)'}" for к in класи)
    if ціль.startswith("<ідентифікатор>"):
        клас, _, поле = ціль.removeprefix("<ідентифікатор>").partition(".")
        return член(клас, поле)
    клас, _, імʼя = ціль.partition(".")
    if not імʼя:
        return н(клас) in пр_н and н(клас) in код_н, клас
    return член(клас, імʼя)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("analysis"), ap.add_argument("design"), ap.add_argument("code")
    ap.add_argument("--glossary")
    а = ap.parse_args()
    an, an_as = parse_puml(а.analysis)
    pr, pr_as = parse_puml(а.design)
    код = parse_code(а.code)
    гл = прочитати_глосарій(а.glossary)
    використано = set()
    пр_н, код_н = {н(k): k for k in pr}, {н(k): k for k in код}
    ст = dict(класів=0, у_проєкті=0, у_коді=0, за_глосарієм=0, атрибутів=0, атр_збережено=0, атр_глосарій=0, застарілих=0)

    def через_глосарій(ключ):
        if ключ not in гл:
            return None
        використано.add(ключ)
        ok, пояснення = ціль_існує(гл[ключ][1], pr, код)
        if not ok:
            ст["застарілих"] += 1
        return ok, пояснення, гл[ключ][2]

    print("1. Поняття моделі аналізу")
    for імʼя, c in an.items():
        ст["класів"] += 1
        p, k = пр_н.get(н(імʼя)), код_н.get(н(імʼя))
        ст["у_проєкті"] += bool(p)
        ст["у_коді"] += bool(k)
        рядок = f"  {імʼя}: проєкт {'+' if p else '−'}, код {'+' if k else '−'}"
        if not (p and k):
            г = через_глосарій(н(імʼя))
            if г:
                ст["за_глосарієм"] += г[0]
                рядок += f"  ↔ глосарій: {г[1]}{'' if г[0] else '  ЗАСТАРІЛИЙ РЯДОК ГЛОСАРІЮ'} ({г[2]})"
        print(рядок)
        атр = []
        for kind, a, _ in c["members"]:
            if kind != "attr":
                continue
            ст["атрибутів"] += 1
            pm = {н(x[1]): x[0] for x in pr[p]["members"]} if p else {}
            in_p = н(a) in pm
            in_k = bool(k) and н(a) in {н(x) for x in код[k]["attrs"] | код[k]["ops"]}
            if in_p and in_k:
                ст["атр_збережено"] += 1
                атр.append(a + (" (операція)" if pm[н(a)] == "op" else ""))
                continue
            г = через_глосарій(н(f"{імʼя}.{a}"))
            if г and г[0]:
                ст["атр_глосарій"] += 1
                атр.append(f"{a} ↔ {г[1]} (глосарій: {г[2]})")
            elif г:
                атр.append(f"{a} ↔ {г[1]}  ЗАСТАРІЛИЙ РЯДОК ГЛОСАРІЮ")
            else:
                атр.append(f"{a} [проєкт {'+' if in_p else '−'}, код {'+' if in_k else '−'}]")
        if атр:
            print(f"      атрибути: {'; '.join(атр)}")

    print("\n2. Асоціації моделі аналізу")
    for a, rel, b, label in an_as:
        pa, pb = пр_н.get(н(a)), пр_н.get(н(b))
        спосіб = "не реалізовано в межах прецедента"
        if pa and pb and any({x[0], x[2]} == {pa, pb} for x in pr_as):
            r = next(x for x in pr_as if {x[0], x[2]} == {pa, pb})
            спосіб = "композиція у проєкті" if "*" in r[1] else (
                "агрегація/асоціація у проєкті" if "o" in r[1] else "асоціація у проєкті")
        else:
            for src, dst in ((pa, b), (pb, a)):
                поле = next((m[1] for m in pr[src]["members"] if н(m[1]) == н(dst) + "ід"), None) if src else None
                if поле:
                    спосіб = f"за ідентифікатором {src}.{поле}"
        print(f"  {a} {rel} {b} «{label.rstrip(' >')}»:\n      {спосіб}")

    print("\n3. Проєктні класи без відповідника в аналізі (артефакти проєктування)")
    for p, c in pr.items():
        if н(p) not in {н(x) for x in an}:
            print(f"  {p} «{c['stereo'] or c['kind']}» → код: {код_н.get(н(p), '—')}")

    print("\n4. Проєкт → код: операції й атрибути")
    розбіжн = 0
    for p, c in pr.items():
        k = код_н.get(н(p))
        if not k:
            print(f"  {p}: класу в коді немає")
            розбіжн += 1
            continue
        for kind, m, _ in c["members"]:
            if kind == "lit":
                continue
            набір = код[k]["ops"] if kind == "op" else код[k]["attrs"] | код[k]["ops"]
            if н(m) not in {н(x) for x in набір}:
                print(f"  {p}.{m} ({'операція' if kind == 'op' else 'атрибут'}): у коді відсутній")
                розбіжн += 1
    for k in код:
        if н(k) not in пр_н and н(k) not in {н(x) for x in an}:
            print(f"  Клас коду поза моделями: {k}")
            розбіжн += 1
    if not розбіжн:
        print("  розбіжностей немає")

    if гл:
        зайві = [гл[к][0] for к in гл if к not in використано]
        print("\n5. Глосарій відповідностей")
        print(f"  рядків {len(гл)}; застосовано {len(використано)}; застарілих (ціль відсутня) {ст['застарілих']}")
        for з in зайві:
            print(f"  не знадобився (поняття простежено напряму або відсутнє в аналізі): {з}")

    print(f"\nПідсумок: понять аналізу {ст['класів']} (у проєкті {ст['у_проєкті']}, у коді {ст['у_коді']}"
          + (f", ще {ст['за_глосарієм']} — за глосарієм" if гл else "") + ");\n"
          f"атрибутів аналізу {ст['атрибутів']} (простежено до коду {ст['атр_збережено']}"
          + (f", ще {ст['атр_глосарій']} — за глосарієм" if гл else "") + f"); розбіжностей проєкт→код {розбіжн}"
          + (f"; застарілих рядків глосарію {ст['застарілих']}" if гл else ""))
    sys.exit(1 if ст["застарілих"] else 0)


if __name__ == "__main__":
    main()

"""FOR UKRAINIAN TEXT: the recorded experiment works on the Ukrainian model, specifications and logs (runs/);
it uses the frozen Ukrainian files of sections 7.1–7.3 (p71-uk, p72-uk, p73-uk). Messages are Ukrainian.

Підрозділ 7.4. Зведений аналіз результатів експерименту (за eval_summary.json і журналами runs/).

  python -I chapters/ch07/code/p74/analyze.py
Виводить: типологію помилок дійсності (усі недійсні відповіді), ефект ремонту, стабільність повторів,
порівняння мов, звʼязок текстової схожості з вердиктом оракула.
"""
import collections
import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
S = json.loads((HERE / "eval_summary.json").read_text(encoding="utf-8"))
CONFS = [c for c in S if not c.startswith("_")]


def runs(conf):
    return {r["id"]: r for r in map(json.loads, (HERE / "runs" / f"{conf}.jsonl").read_text(encoding="utf-8").splitlines())}


def kind(row):
    """Категорія помилки дійсності (типологія п. 7.4.6)."""
    t, m = row["ocl"], row["msg"]
    if m.startswith("нестандартний") or "(null)" in m:
        return "Г10 нестандартна конструкція, пропущена рушієм"
    if not re.search(r"\bcontext\b", t):
        return "Г1 немає контексту"
    if "Unrecognized context" in m:
        return "Г2 вигаданий клас контексту"
    if "'" in t and re.search(r"[А-Яа-яІіЇїЄє]'[А-Яа-яІіЇїЄє]", t):
        return "Г3 ASCII-апостроф в ідентифікаторі"
    if "Unrecognized variable" in m:
        name = re.search(r"Unrecognized variable: \((.*?)\)", m).group(1)
        lits = {"створено", "оплачено", "готується", "готово", "переданоКурʼєру", "доставлено", "скасовано",
                "оплата", "повернення", "картка", "готівка", "гаманець"}
        if name in lits:
            return "Г4 некваліфікований літерал переліку"
        return "Г5 вигадане або недоступне імʼя"
    if re.search(r"Cannot find operation \((>=|<=|>|<|=|\+|-)\(.*?\)\) for the type \((Гроші|ДатаЧас|КодЗамовлення)", m):
        return "Г6 тип даних як примітив"
    if "Cannot find operation" in m or "Collection sum" in m:
        return "Г7 неіснуюча операція або сигнатура"
    if "collection" in m:
        return "Г8 одиночне значення як колекція"
    return "Г9 синтаксис інших мов (граматика)"


def main():
    print("=== Типологія помилок дійсності (недійсні відповіді за конфігураціями)")
    tab = collections.defaultdict(collections.Counter)
    for c in CONFS:
        for r in S[c]["rows"]:
            if not r["valid"]:
                tab[kind(r)][c] += 1
    cols = [c for c in CONFS if "-t" not in c]
    print("категорія".ljust(50) + "".join(c.rjust(7) for c in cols) + "  усього")
    for k in sorted(tab):
        print(k.ljust(50) + "".join(str(tab[k][c]).rjust(7) for c in cols) + f"  {sum(tab[k][c] for c in cols):6}")

    print("\n=== Ремонт рушієм (uk-Р, en-Р)")
    for c in ("uk-Р", "en-Р"):
        rr = runs(c)
        base = {r["id"]: r for r in S[c.replace("Р", "П")]["rows"]}
        fixed = [k for k, r in rr.items() if len(r["history"]) > 1]
        after = {r["id"]: r for r in S[c]["rows"]}
        ok = [k for k in fixed if after[k]["valid"]]
        better = [k for k in fixed if after[k]["verdict"] == "еквівалентне"]
        print(f"{c}: ремонтувалися {len(fixed)} ({', '.join(fixed)}); стали дійсними {len(ok)}; "
              f"з них еквівалентними {len(better)} ({', '.join(better)}); ітерацій ремонту "
              f"{sum(len(r['history']) - 1 for r in rr.values())}")

    print("\n=== Відповіді аналітика (uk-РА відносно uk-Р)")
    rr = runs("uk-РА")
    a = {r["id"]: r for r in S["uk-РА"]["rows"]}
    b = {r["id"]: r for r in S["uk-Р"]["rows"]}
    asked = {k: sum(1 for h in r["history"] if h.get("kind") == "ремонт (аналітик)") for k, r in rr.items()}
    print(f"запитань аналітикові: {sum(asked.values())} для {sum(1 for v in asked.values() if v)} специфікацій")
    for k in a:
        if a[k]["verdict"] != b[k]["verdict"]:
            print(f"  {k:4} {b[k]['verdict']:15} → {a[k]['verdict']:15} (запитань {asked[k]})")

    print("\n=== Стабільність: uk-П з температурою 0,7, три зерна")
    seeds = [c for c in CONFS if c.startswith("uk-П-t")]
    ok = {c: {r["id"] for r in S[c]["rows"] if r["verdict"] == "еквівалентне"} for c in seeds}
    allok = set.intersection(*ok.values())
    anyok = set.union(*ok.values())
    t0 = {r["id"] for r in S["uk-П"]["rows"] if r["verdict"] == "еквівалентне"}
    print(f"правильних у кожному повторі: {[len(v) for v in ok.values()]}; у всіх трьох {len(allok)}; "
          f"хоча б в одному (pass@3) {len(anyok)}; за температури 0: {len(t0)}")
    print(f"  нестабільні (правильні не в усіх): {', '.join(sorted(anyok - allok))}")
    texts = collections.defaultdict(set)
    for c in seeds:
        for r in S[c]["rows"]:
            texts[r["id"]].add(re.sub(r"\s+", " ", r["ocl"]))
    print(f"  різних текстів відповіді на специфікацію: середнє "
          f"{sum(len(v) for v in texts.values()) / len(texts):.2f}; однакові в усіх трьох: "
          f"{sum(1 for v in texts.values() if len(v) == 1)}")

    print("\n=== Мова специфікації (П і Р)")
    for s in ("М", "П", "Р"):
        u = {r["id"]: r["verdict"] for r in S[f"uk-{s}"]["rows"]}
        e = {r["id"]: r["verdict"] for r in S[f"en-{s}"]["rows"]}
        only_e = [k for k in u if e[k] == "еквівалентне" != u[k]]
        only_u = [k for k in u if u[k] == "еквівалентне" != e[k]]
        print(f"{s}: правильні лише en — {', '.join(only_e) or '—'}; лише uk — {', '.join(only_u) or '—'}")
    langdrift = 0
    for c in CONFS:
        for r in runs(c).values():
            txt = r["history"][0]["text"]
            if re.search(r"[ыэъё]", txt):
                langdrift += 1
    print(f"відповідей з російськими літерами (ы, э, ъ, ё): {langdrift}")

    print("\n=== Текстова схожість і вердикт (усі дійсні та недійсні відповіді основних конфігурацій)")
    rows = [r for c in cols for r in S[c]["rows"]]
    eq = [r["sim"] for r in rows if r["verdict"] == "еквівалентне"]
    ne = [r["sim"] for r in rows if r["valid"] and r["verdict"] not in ("еквівалентне", "не обчислюється")]
    inv = [r["sim"] for r in rows if not r["valid"]]

    def st(x):
        x = sorted(x)
        return f"n={len(x)}, середнє {sum(x) / len(x):.2f}, медіана {x[len(x) // 2]:.2f}, мін {x[0]:.2f}, макс {x[-1]:.2f}"
    print("еквівалентні:          " + st(eq))
    print("дійсні не еквівалентні: " + st(ne))
    print("недійсні:              " + st(inv))
    hi_wrong = sum(1 for x in ne if x >= 0.85)
    lo_right = sum(1 for x in eq if x < 0.6)
    print(f"дійсних хибних зі схожістю ≥ 0,85: {hi_wrong} з {len(ne)}; правильних зі схожістю < 0,6: {lo_right} з {len(eq)}")
    # площа під ROC: імовірність, що випадкове правильне має вищу схожість за випадкове дійсне хибне
    auc = sum((a > b) + 0.5 * (a == b) for a in eq for b in ne) / (len(eq) * len(ne))
    print(f"AUC (правильні проти дійсних хибних): {auc:.2f}")
    best = max(((t, sum(1 for x in eq if x >= t) + sum(1 for x in ne if x < t)) for t in [i / 100 for i in range(101)]),
               key=lambda p: p[1])
    print(f"найкращий поріг схожості {best[0]:.2f}: правильна класифікація {best[1]} з {len(eq) + len(ne)} "
          f"({100 * best[1] / (len(eq) + len(ne)):.1f} %)")


if __name__ == "__main__":
    main()

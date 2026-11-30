"""Завдання 2.2-4. Аналіз відповідей міні-опитування й порівняння з тезами табл. 2.16.

  python solutions/ch02/2.2/survey/analyze.py responses.csv

Формат CSV — responses_template.csv: багатозначні відповіді розділено «|». Для кожної тези У1–У8
обчислюється частка і 95 % довірчий інтервал Вільсона, щоб мала вибірка не створювала ілюзії точності.
"""
import csv
import math
import sys
from collections import Counter
from pathlib import Path


def wilson(k, n, z=1.96):
    if n == 0:
        return 0, 0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0, c - h), min(1, c + h)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8")))
    n = len(rows)
    many = lambda r, q: {x.strip() for x in r[q].split("|") if x.strip()}  # noqa: E731
    print(f"Респондентів: {n}; ролі: {dict(Counter(r['Q1_роль'] for r in rows))}")
    for q in ("Q3_діаграми", "Q4_форма", "Q5_мета", "Q7_перешкоди"):
        c = Counter(x for r in rows for x in many(r, q))
        print(f"\n{q}:")
        for k, v in c.most_common():
            lo, hi = wilson(v, n)
            print(f"  {k:<40} {v:>2}/{n}  ({v / n:.0%}, 95 % ДІ {lo:.0%}–{hi:.0%})")

    def частка(pred):
        k = sum(1 for r in rows if pred(r))
        lo, hi = wilson(k, n)
        return f"{k}/{n} ({k / max(n, 1):.0%}; ДІ {lo:.0%}–{hi:.0%})"

    арх = {"архітектурна схема", "компонентів/розгортання", "C4"}
    print("\nПорівняння з табл. 2.16 (теза → частка у вибірці)")
    print("  У6  архітектурні схеми частіше за класи:",
          частка(lambda r: bool(many(r, "Q3_діаграми") & арх)), "проти",
          частка(lambda r: "класів" in many(r, "Q3_діаграми")))
    print("  У7  ескіз/дошка/фото серед форм:", частка(lambda r: bool(many(r, "Q4_форма") & {"дошка/папір", "фото дошки"})))
    print("  У1  текстова нотація в репозиторії:", частка(lambda r: "текстова нотація" in many(r, "Q4_форма")))
    print("  У8  остання діаграма оновлюється з кодом:", частка(lambda r: r["Q6_доля"] == "оновлюється"))
    print("  У5  перешкода — знання й навички:", частка(lambda r: "брак знань" in many(r, "Q7_перешкоди")),
          "| інструменти:", частка(lambda r: "інструменти" in many(r, "Q7_перешкоди")))
    print("  —   генерування коду як мета:", частка(lambda r: "генерування коду" in many(r, "Q5_мета")))
    print("  —   LLM для діаграм (пробував або регулярно):", частка(lambda r: r["Q8_LLM"] in ("пробував", "регулярно")))


if __name__ == "__main__":
    main()

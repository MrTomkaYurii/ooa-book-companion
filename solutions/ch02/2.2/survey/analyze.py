"""Exercise 2.2-4. Analyse the answers of the mini survey and compare them with the theses of Table 2.16.

  python solutions/ch02/2.2/survey/analyze.py responses.csv

The CSV format is responses_template.csv: multi-valued answers are separated by "|". For every thesis U1–U8
the proportion and the 95 % Wilson confidence interval are computed, so that a small sample does not give an illusion of precision.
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
    print(f"Respondents: {n}; roles: {dict(Counter(r['Q1_role'] for r in rows))}")
    for q in ("Q3_diagrams", "Q4_form", "Q5_goal", "Q7_obstacles"):
        c = Counter(x for r in rows for x in many(r, q))
        print(f"\n{q}:")
        for k, v in c.most_common():
            lo, hi = wilson(v, n)
            print(f"  {k:<40} {v:>2}/{n}  ({v / n:.0%}, 95 % CI {lo:.0%}–{hi:.0%})")

    def share(pred):
        k = sum(1 for r in rows if pred(r))
        lo, hi = wilson(k, n)
        return f"{k}/{n} ({k / max(n, 1):.0%}; CI {lo:.0%}–{hi:.0%})"

    arch = {"architecture sketch", "component/deployment", "C4"}
    print("\nComparison with Table 2.16 (thesis → proportion in the sample)")
    print("  U6  architecture sketches more frequent than class diagrams:",
          share(lambda r: bool(many(r, "Q3_diagrams") & arch)), "versus",
          share(lambda r: "class" in many(r, "Q3_diagrams")))
    print("  U7  sketch/whiteboard/photo among the forms:", share(lambda r: bool(many(r, "Q4_form") & {"whiteboard/paper", "whiteboard photo"})))
    print("  U1  textual notation in the repository:", share(lambda r: "textual notation" in many(r, "Q4_form")))
    print("  U8  the last diagram is updated with the code:", share(lambda r: r["Q6_fate"] == "updated"))
    print("  U5  obstacle: knowledge and skills:", share(lambda r: "lack of knowledge" in many(r, "Q7_obstacles")),
          "| tools:", share(lambda r: "tools" in many(r, "Q7_obstacles")))
    print("  —   code generation as a goal:", share(lambda r: "code generation" in many(r, "Q5_goal")))
    print("  —   LLMs for diagrams (tried or regularly):", share(lambda r: r["Q8_LLM"] in ("tried", "regularly")))


if __name__ == "__main__":
    main()

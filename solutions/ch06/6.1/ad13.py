"""Exercise 6.1-5. Rule AD13: an action name contains the stem of a term of glossary v3.

  python solutions/ch06/6.1/ad13.py [<model.act> ...]

The stem is the first N letters of a word (as in glossary_check.py, N = 5); words of terms shorter than 3 letters are
ignored. The results for N = 4 and N = 6 are shown for comparison.
"""
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from activity_check import parse  # noqa: E402
from glossary_check import parts  # noqa: E402

terms = [r["term"] for r in csv.DictReader((ROOT / "chapters/ch05/code/p54/glossary_v3.csv").open(encoding="utf-8"),
                                             delimiter=";")]
norm = lambda w: w.lower().replace("'", "ʼ").replace("’", "ʼ")


def ad13(model, n):
    stems = {norm(p)[:n]: t for t in terms for p in parts(t)}
    result = []
    for node in model["nodes"].values():
        if node["kind"] == "action":
            words = [norm(w) for w in parts(node["label"])]
            hit = sorted({stems[w[:n]] for w in words if w[:n] in stems})
            result.append((node["label"], hit))
    return result


for path in map(Path, sys.argv[1:] or [ROOT / "chapters/ch06/code/p61/order_process_v2.act"]):
    model = parse(path)
    print(path.name)
    for label, hit in ad13(model, 5):
        print(f"   [{'yes' if hit else 'NO '}] {label:<36} {', '.join(hit)}")
    for n in (4, 5, 6):
        rows = ad13(model, n)
        print(f"   N={n}: actions passing {sum(bool(h) for _l, h in rows)} of {len(rows)}")

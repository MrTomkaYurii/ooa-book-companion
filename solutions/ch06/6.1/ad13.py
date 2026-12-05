"""Exercise 6.1-5. Rule AD13: an action name contains the stem of a glossary term.

FOR UKRAINIAN TEXT: the exercise was run on the Ukrainian artefacts, so inputs and output stay Ukrainian.

Завдання 6.1-5. Правило АД13: назва дії містить основу хоча б одного терміна глосарію v3.

  python solutions/ch06/6.1/ad13.py [<модель.act> ...]

Основа — перші N літер слова (як у glossary_check.py, N = 5); слова термінів, коротші за 3 літери, не
враховуються. Для порівняння показано результат для N = 4 і N = 6.
"""
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from activity_check_uk import parse  # noqa: E402
from glossary_check_uk import parts  # noqa: E402

terms = [r["термін"] for r in csv.DictReader((ROOT / "chapters/ch05/code/p54-uk/glossary_v3.csv").open(encoding="utf-8"),
                                             delimiter=";")]
norm = lambda w: w.lower().replace("'", "ʼ").replace("’", "ʼ")


def ad13(model, n):
    stems = {norm(p)[:n]: t for t in terms for p in parts(t)}
    result = []
    for node in model["nodes"].values():
        if node["kind"] == "дія":
            words = [norm(w) for w in parts(node["label"])]
            hit = sorted({stems[w[:n]] for w in words if w[:n] in stems})
            result.append((node["label"], hit))
    return result


for path in map(Path, sys.argv[1:] or [ROOT / "chapters/ch06/code/p61-uk/order_process_v2.act"]):
    model = parse(path)
    print(path.name)
    for label, hit in ad13(model, 5):
        print(f"   [{'так' if hit else 'НІ '}] {label:<36} {', '.join(hit)}")
    for n in (4, 5, 6):
        rows = ad13(model, n)
        print(f"   N={n}: проходять {sum(bool(h) for _l, h in rows)} з {len(rows)} дій")

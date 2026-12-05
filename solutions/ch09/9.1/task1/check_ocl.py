"""Оракул етапу інваріантів: розбір, імена атрибутів і значення на двох знімках (допустимому і порушному)."""
import copy
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
from model_evolution_uk import parse_domain  # noqa: E402
from ssd_check_uk import Model, World, Evaluator, ocl_parse  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
PUML = """class Клієнт {
  балансБалів : Integer
}
class Замовлення {
  балиСписано : Integer
  сумаЗначення : Integer
}
Клієнт "1" -- "0..*" Замовлення : оформлює >
"""
tmp = Path(tempfile.mkdtemp()) / "m.puml"
tmp.write_text(PUML, encoding="utf-8")
model = Model(parse_domain(str(tmp)), ["Клієнт -- Замовлення : клієнт / замовлення"])


def snap(balance, spent, total):
    return {"обʼєкти": {"к1": {"клас": "Клієнт", "балансБалів": balance},
                       "з1": {"клас": "Замовлення", "балиСписано": spent, "сумаЗначення": total}},
            "звʼязки": [["з1", "клієнт", "к1"]]}


# допустимий: було 80 балів, списано 60 з 200 грн, лишилося 20
SNAPS = {"допустимий": snap(20, 60, 200), "порушний (баланс -1, списано 61 з 200)": snap(-1, 61, 200)}
text = Path(sys.argv[1]).read_text(encoding="utf-8")
ctx = None
for line in text.splitlines():
    if line.startswith("context"):
        ctx = line.split()[1]
    m = re.match(r"inv\s+(\S+):\s*(.+)", line.strip())
    if not m:
        continue
    res = []
    for label, s in SNAPS.items():
        w = World(model, copy.deepcopy(s), "2026-01-01T00:00", 1)
        try:
            ast = ocl_parse(m.group(2))
            res.append(f"{label}: {[bool(Evaluator(w).ev(ast, {'self': r})) for r in w.all_instances(ctx)][0]}")
        except Exception as e:  # noqa: BLE001
            res.append(f"{label}: помилка {type(e).__name__}: {str(e)[:60]}")
    print(f"{ctx}.{m.group(1)}\n    " + "\n    ".join(res))

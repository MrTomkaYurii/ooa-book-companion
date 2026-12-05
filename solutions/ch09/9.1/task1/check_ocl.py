"""Oracle of the invariant stage: parsing, attribute names and values on two snapshots (admissible and violating)."""
import copy
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
from model_evolution import parse_domain  # noqa: E402
from ssd_check import Model, World, Evaluator, ocl_parse  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
PUML = """class Customer {
  pointsBalance : Integer
}
class Order {
  pointsRedeemed : Integer
  totalValue : Integer
}
Customer "1" -- "0..*" Order : places >
"""
tmp = Path(tempfile.mkdtemp()) / "m.puml"
tmp.write_text(PUML, encoding="utf-8")
model = Model(parse_domain(str(tmp)), ["Customer -- Order : customer / order"])


def snap(balance, spent, total):
    return {"objects": {"c1": {"class": "Customer", "pointsBalance": balance},
                        "o1": {"class": "Order", "pointsRedeemed": spent, "totalValue": total}},
            "links": [["o1", "customer", "c1"]]}


# admissible: the balance was 80 points, 60 redeemed of 200 UAH, 20 left
SNAPS = {"admissible": snap(20, 60, 200), "violating (balance -1, 61 redeemed of 200)": snap(-1, 61, 200)}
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
            res.append(f"{label}: error {type(e).__name__}: {str(e)[:60]}")
    print(f"{ctx}.{m.group(1)}\n    " + "\n    ".join(res))

"""Exercise 4.2-6. Relation of the "Order" service use cases to the platform use cases (figures 4.8–4.9)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from uc_check import parse  # noqa: E402

platform = parse([ROOT / "chapters/ch04/code/p42" / f for f in ("uc_v2_client.puml", "uc_v2_seller_courier.puml")])
service = parse([HERE / "uc_service.puml"])
trace = json.loads((HERE / "trace.json").read_text(encoding="utf-8"))
names = {n.split()[0]: n for n in platform["cases"].values()}
used = set()
print("Service use case → platform use cases in whose realisation the service takes part")
for alias, name in service["cases"].items():
    key = name.split()[0]
    targets = trace.get(key, [])
    used |= set(targets)
    print(f"   {name:<46} → " + (", ".join(names.get(t, t + " (DOES NOT EXIST)") for t in targets) or "NONE"))
rest = sorted(set(names) - used, key=lambda x: int(x[2:]))
print("Platform use cases without the «Order» service: " + "; ".join(names[r] for r in rest))
actors = set(service["actors"].values())
shared = actors & set(platform["actors"].values())
print(f"Service actors {len(actors)}; shared with platform actors: {len(shared)}")

"""Завдання 4.2-6. Звʼязок прецедентів сервісу «Замовлення» з прецедентами платформи (рис. 4.8–4.9)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from uc_check_uk import parse  # noqa: E402

platform = parse([ROOT / "chapters/ch04/code/p42-uk" / f for f in ("uc_v2_client.puml", "uc_v2_seller_courier.puml")])
service = parse([HERE / "uc_service.puml"])
trace = json.loads((HERE / "trace.json").read_text(encoding="utf-8"))
names = {n.split()[0]: n for n in platform["cases"].values()}
used = set()
print("Прецедент сервісу → прецеденти платформи, у реалізації яких сервіс бере участь")
for alias, name in service["cases"].items():
    key = name.split()[0]
    targets = trace.get(key, [])
    used |= set(targets)
    print(f"   {name:<46} → " + (", ".join(names.get(t, t + " (НЕ ІСНУЄ)") for t in targets) or "НЕМАЄ"))
rest = sorted(set(names) - used, key=lambda x: int(x[2:]))
print("Прецеденти платформи без участі сервісу «Замовлення»: " + "; ".join(names[r] for r in rest))
actors = set(service["actors"].values())
shared = actors & set(platform["actors"].values())
print(f"Акторів сервісу {len(actors)}; спільних з акторами платформи: {len(shared)}")

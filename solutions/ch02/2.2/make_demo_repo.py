"""Exercise 2.2-2. A synthetic git repository with a known answer to check the "tombstone" criterion.

  python solutions/ch02/2.2/make_demo_repo.py <folder>

Scenarios (commit dates are set explicitly):
  orders/   model and code change together                               → not a tombstone
  delivery/ model created 2025-01, code changed 5 times up to 2025-09    → tombstone
  payments/ the model lags by 60 days, but the code changed once         → not a tombstone (one commit)
  catalog/  the model was updated after the code (code 2025-03, model 2025-04) → not a tombstone
  courier/  only reformatting of the model 2025-10 after substantive code changes → NOT detected (false negative)
"""
import os
import subprocess
import sys
from pathlib import Path

d = Path(sys.argv[1])
d.mkdir(parents=True, exist_ok=True)


def run(*a, date=None):
    env = dict(os.environ)
    if date:
        env.update(GIT_AUTHOR_DATE=date + "T12:00:00", GIT_COMMITTER_DATE=date + "T12:00:00")
    subprocess.run(["git", "-C", str(d), *a], check=True, capture_output=True, env=env)


def commit(path, text, date, msg):
    p = d / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    run("add", path)
    run("-c", "user.name=demo", "-c", "user.email=demo@example.invalid", "commit", "-qm", msg, date=date)


run("init", "-q")
commit("orders/order.puml", "@startuml\nclass Order\n@enduml\n", "2025-01-10", "orders model")
commit("orders/order.py", "class Order: pass\n", "2025-01-11", "orders code")
commit("orders/order.puml", "@startuml\nclass Order {\n id\n}\n@enduml\n", "2025-06-01", "orders model v2")
commit("orders/order.py", "class Order:\n    id = None\n", "2025-06-02", "orders code v2")
commit("delivery/delivery.puml", "@startuml\n[*] --> Assigned\n@enduml\n", "2025-01-15", "delivery model")
for i, m in enumerate(["03", "04", "06", "08", "09"]):
    commit("delivery/delivery.py", f"STATE = {i}\n", f"2025-{m}-01", f"delivery code {i}")
commit("payments/payment.puml", "@startuml\nclass Payment\n@enduml\n", "2025-02-01", "payments model")
commit("payments/payment.py", "class Payment: ...\n", "2025-04-02", "payments code")
commit("catalog/catalog.py", "class Item: ...\n", "2025-03-01", "catalog code")
commit("catalog/catalog.puml", "@startuml\nclass Item\n@enduml\n", "2025-04-01", "catalog model")
commit("courier/courier.puml", "@startuml\nclass Courier\n@enduml\n", "2025-01-20", "courier model")
for i, m in enumerate(["02", "05", "07"]):
    commit("courier/courier.py", f"class Courier:\n    v = {i}\n", f"2025-{m}-01", f"courier code {i}")
commit("courier/courier.puml", "@startuml\n\nclass Courier\n\n@enduml\n", "2025-10-01", "courier model: whitespace only")
print("demo repository:", d)

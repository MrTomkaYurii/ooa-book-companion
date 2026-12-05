"""Exercise 3.4-5. A C4 container diagram in PlantUML from an LLM: syntax and structural check.

  python solutions/ch03/3.4/llm_c4.py     - 3 runs (cache in runs/)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from ad_check import c4_elements  # noqa: E402
from llm import ask, code_block  # noqa: E402

JAR = Path(os.environ.get("OOA_TOOLCHAINS", ROOT.parent / "tools" / "vendor")) / "plantuml.jar"
PROMPT = """Build a C4 model container diagram in PlantUML (library <C4/C4_Container>) for a food ordering
and delivery platform.
Description: customers use a mobile app, merchants a web portal, couriers their own mobile app.
All apps reach the platform through an API gateway. The platform consists of services for the bounded contexts
Customers, Catalog, Order, Payments, Delivery (container names: "<Name> service", for example "Order service").
The Order service gets prices from the catalog and initiates payment in payments. Payments works with an external
payment provider. Payments notifies Order that a payment is confirmed (event PaymentConfirmed), Order notifies
Delivery (event OrderPaid), Delivery notifies Order (event DeliveryCompleted); events are passed through an
event broker. Every service has its own data schema in a relational DBMS.
Answer with PlantUML only in a single ``` block, without explanations."""
SERVICES = ["Customers", "Catalog", "Order", "Payments", "Delivery"]
EVENTS = [("PaymentConfirmed", "Payments", "Order"), ("OrderPaid", "Order", "Delivery"),
          ("DeliveryCompleted", "Delivery", "Order")]

import re  # noqa: E402
REL = re.compile(r'^\s*(?:Rel\w*|BiRel\w*)\(\s*(\w+)\s*,\s*(\w+)\s*(?:,\s*"([^"]*)")?')

for seed in (1, 2, 3):
    rec = ask(HERE, f"c4_s{seed}", PROMPT, seed=seed)
    f = Path(tempfile.mkdtemp()) / "c4.puml"
    f.write_text(code_block(rec["content"]), encoding="utf-8")
    r = subprocess.run(["java", "-Djava.awt.headless=true", "-jar", str(JAR), "-charset", "UTF-8", "-checkonly", str(f)],
                       capture_output=True)
    r2 = subprocess.run(["java", "-Djava.awt.headless=true", "-jar", str(JAR), "-charset", "UTF-8", "-tsvg", str(f)],
                        capture_output=True)
    ok = r.returncode == 0 and r2.returncode == 0
    print(f"== run {seed}: PlantUML syntax and rendering: {'yes' if ok else 'NO'}")
    if not ok:
        print("   " + (r.stderr + r2.stderr).decode("utf-8", "replace").strip().replace(str(f), "c4.puml")[:300])
    els, rels = c4_elements(f)
    labels = [m.groups() for m in map(REL.match, f.read_text(encoding="utf-8").splitlines()) if m]
    dangling = [(a, b) for a, b, _l in labels if a not in els or b not in els]
    names = {e["name"] for e in els.values()}
    ids = {e["name"]: k for k, e in els.items()}
    missing = [s for s in SERVICES if f"{s} service" not in names]
    brokers = [e["name"] for e in els.values() if "Queue" in e["kind"] or "broker" in e["name"].lower()]
    dbs = [e["name"] for e in els.values() if "Db" in e["kind"]]
    print(f"   elements {len(els)}, relationships {len(labels)}, relationships with unknown elements {len(dangling)}"
          + (f": {dangling[:4]}" if dangling else ""))
    print(f"   services without a container by the name pattern: {', '.join(missing) or 'none'}; "
          f"brokers {len(brokers)}; databases {len(dbs)}")
    broker = ids.get(brokers[0]) if brokers else None
    for event, publisher, subscriber in EVENTS:
        p, s = ids.get(f"{publisher} service"), ids.get(f"{subscriber} service")
        pub = any(a == p and b == broker and event in (lab or "") for a, b, lab in labels)
        sub = any(a == broker and b == s and event in (lab or "") for a, b, lab in labels)
        direct = any(a == p and b == s and event in (lab or "") for a, b, lab in labels)
        print(f"   {event}: publisher->broker {'yes' if pub else 'no'}, broker->subscriber {'yes' if sub else 'no'}"
              + (", there is a direct relationship bypassing the broker" if direct else ""))

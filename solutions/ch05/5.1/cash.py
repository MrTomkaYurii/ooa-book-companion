"""Exercise 5.1-4. Defect GR10 (cash): (a) remove cash from the iteration; (b) add a path in the state machine.

  python solutions/ch05/5.1/cash.py

Both variants are built from the version 4 artefacts (requirements, specifications, stories, state machine,
glossary v2, model v3); variant (b) takes from the book's version 5 only the changes related to cash.
"""
import difflib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P43, P51, P54 = (ROOT / x for x in ("chapters/ch04/code/p43", "chapters/ch05/code/p51", "chapters/ch05/code/p54"))
sys.stdout.reconfigure(encoding="utf-8")


def read(p):
    return p.read_text(encoding="utf-8")


def replace(text, old, new, count=1):
    assert text.count(old) == count, (old, text.count(old))
    return text.replace(old, new)


base = {"requirements.json": read(P43 / "requirements_v4.json"), "uc_specs.md": read(P43 / "uc_specs_v2.md"),
        "stories.feature": read(P43 / "stories_v2.feature"), "order_states.puml": read(P43 / "order_states_v4.puml"),
        "glossary.csv": read(P51 / "glossary_v2.csv"), "domain.puml": read(P51 / "domain_v3.puml")}

# common to both: relative paths to the models in the requirements
req = json.loads(base["requirements.json"])
rel = "../../../../chapters/ch04/code/p43/"
req["models"]["state_machine"] = "order_states.puml"
req["models"]["domain"] = "domain.puml"
for k in ("ocl", "adr"):
    req["models"][k] = rel + req["models"][k]
req["models"]["c4"] = [rel + x for x in req["models"]["c4"]]
dump = lambda d: json.dumps(d, ensure_ascii=False, indent=1) + "\n"
base["requirements.json"] = dump(req)

# ---------- (a) cash removed ----------
a = dict(base)
a["glossary.csv"] = replace(a["glossary.csv"], "The means of settlement chosen by a customer: card, cash or wallet",
                            "The means of online settlement chosen by a customer: card or wallet")
a["domain.puml"] = replace(a["domain.puml"], "\n  cash\n", "\n")

# ---------- (b) a path for cash orders ----------
b = dict(base)
sm = b["order_states.puml"]
sm = replace(sm, "created --> cancelled : after(15 min)\n",
             "created --> preparing : merchantAccepted [paymentMethod = cash]\n"
             "created --> cancelled : after(15 min) [paymentMethod <> cash]\n")
sm = replace(sm, "handedToCourier --> delivered : confirmDelivery\n",
             "handedToCourier --> delivered : confirmDelivery [paymentMethod = cash] / recordCashPayment\n"
             "handedToCourier --> delivered : confirmDelivery [paymentMethod <> cash]\n")
b["order_states.puml"] = sm
v5 = json.loads(read(P54 / "requirements_v5.json"))
r5 = {r["id"]: r for r in v5["system_requirements"]}
needs5 = {r["id"]: r for r in v5["stakeholder_requirements"]}
reqb = json.loads(b["requirements.json"])
known = {r["id"] for r in reqb["stakeholder_requirements"]}
for key in ("SR-26", "SR-27"):
    new = json.loads(json.dumps(r5[key]))
    new["trace"] = [t for t in new["trace"] if not t.startswith(("attribute:Order.paymentMethod", "ocl:G1"))]
    reqb["system_requirements"].append(new)
    if new["parent"] not in known:
        reqb["stakeholder_requirements"].append(needs5[new["parent"]])
        known.add(new["parent"])
for r in reqb["system_requirements"]:
    if r["id"] == "SR-04":
        r["text"] = r5["SR-04"]["text"]
b["requirements.json"] = dump(reqb)
specs3 = read(P54 / "uc_specs_v3.md")
cash_ext = specs3[specs3.index("5a. The customer has chosen to pay in cash:"):specs3.index("Requirements: SR-11, SR-25, SR-27")]
b["uc_specs.md"] = replace(b["uc_specs.md"], "Requirements: SR-11, SR-25\n", cash_ext + "Requirements: SR-11, SR-25, SR-27\n")
b["uc_specs.md"] = replace(b["uc_specs.md"], "an unpaid order moves", "an unpaid order with online payment moves")
g = b["glossary.csv"]
for old, new in (("A person who carries paid orders", "A person who carries orders"),
                 ("An assignment to a courier to bring a paid order", "An assignment to a courier to bring an accepted order"),
                 ("A record of charging money from a customer for a particular order",
                  "A record of receiving money from a customer for a particular order, online or in cash on handover")):
    g = replace(g, old, new)
EOL = chr(10)
g = replace(g, "attribute:Payment.method" + EOL, "attribute:Payment.method, attribute:Order.paymentMethod" + EOL)
b["glossary.csv"] = g
b["domain.puml"] = replace(b["domain.puml"], "class Order {\n", "class Order {\n  paymentMethod : PaymentMethod\n")

UC = [P43 / "uc_v3_client.puml", P43 / "uc_v3_seller_courier.puml"]


def tool(name, *args):
    r = subprocess.run([sys.executable, str(ROOT / "tools" / name), *map(str, args)], capture_output=True, encoding="utf-8")
    return r.stdout if r.stdout else r.stderr


for code, title, files in (("a", "(a) cash removed", a), ("b", "(b) a path for cash", b)):
    d = HERE / f"cash_{code}"
    d.mkdir(exist_ok=True)
    for name, text in files.items():
        (d / name).write_text(text, encoding="utf-8", newline="\n")
    report = []
    report.append("== glossary_check\n" + tool("glossary_check.py", d / "glossary.csv", d / "requirements.json",
                  d / "uc_specs.md", d / "stories.feature", "--models", d / "domain.puml", d / "order_states.puml"))
    report.append("== req_check\n" + tool("req_check.py", d / "requirements.json"))
    values = ["card", "wallet"] if code == "a" else ["card", "cash"]
    for value in values:
        for kind, f in (("uc", "uc_specs.md"), ("stories", "stories.feature")):
            report.append(f"== spec_check {kind}, paymentMethod={value}\n" + tool(
                "spec_check.py", kind, d / f, d / "requirements.json", d / "order_states.puml", *UC,
                "--var", f"paymentMethod={value}"))
    (d / "report.out.txt").write_text("\n".join(report), encoding="utf-8", newline="\n")
    print(f"===== {title}")
    for block in report:
        lines = block.splitlines()
        keep = [x for x in lines if x.startswith(("Total", "Execution")) or x.startswith("[NO")
                or (x.startswith("      ") and not x.startswith("      US")) or x.strip().startswith("[NO ] U")]
        print(lines[0])
        for x in keep:
            print("   " + x.strip()[:200])
    print("-- size of the changes against version 4 (changed lines: added + removed)")
    total = 0
    for name, text in files.items():
        diff = [l for l in difflib.unified_diff(base[name].splitlines(), text.splitlines(), lineterm="", n=0)
                if l[:1] in "+-" and not l.startswith(("+++", "---"))]
        total += len(diff)
        print(f"   {name:<20}{len(diff):>4}")
    print(f"   {'total':<20}{total:>4}; artefacts changed {sum(base[n] != files[n] for n in files)} of {len(files)}")

"""Exercise 5.4-4. The "extract class" refactoring (Cart) on model v4 with checks at every step.

  python solutions/ch05/5.4/refactor_cart.py

Step 0 is the base state; step 1 changes the domain model only (an intermediate check); step 2 propagates the change
to the glossary, requirements and OCL; then the versions are compared and the scenarios are regressed.
"""
import difflib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P43, P54 = ROOT / "chapters/ch04/code/p43", ROOT / "chapters/ch05/code/p54"
OUT = HERE / "cart"
OUT.mkdir(exist_ok=True)
sys.stdout.reconfigure(encoding="utf-8")


def read(p):
    return p.read_text(encoding="utf-8")


def sub(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def write(name, text):
    (OUT / name).write_text(text, encoding="utf-8", newline="\n")
    return OUT / name


base = {"domain.puml": read(P54 / "domain_v4.puml"), "glossary.csv": read(P54 / "glossary_v3.csv"),
        "requirements.json": read(P54 / "requirements_v5.json"), "rules.ocl": read(P54 / "delivery_v2.ocl"),
        "uc_specs.md": read(HERE / "uc_specs_v4.md"), "stories.feature": read(HERE / "stories_v3.feature"),
        "order_states.puml": read(P54 / "order_states_v5.puml")}
new = dict(base)
new["domain.puml"] = sub(base["domain.puml"], "class Order {\n", """class Cart {
  updated : DateTime
  /total : Money
}
class CartItem {
  qty : Integer
}
class Order {
""")
new["domain.puml"] = sub(new["domain.puml"], "Order \"0..*\" -- \"1\" Merchant : placed at >\n",
    "Order \"0..*\" -- \"1\" Merchant : placed at >\n"
    "Customer \"1\" -- \"0..1\" Cart : collects >\n"
    "Cart \"1\" *-- \"0..*\" CartItem : holds >\n"
    "CartItem \"0..*\" -- \"1\" Product : selected >\n")
rows = new["glossary.csv"].splitlines()
i = next(k for k, r in enumerate(rows) if r.startswith("Cart;"))
fields = rows[i].split(";")
fields[7] = "class:Cart"
rows[i] = ";".join(fields)
rows.append("Cart item;class;A line of a cart with a selected product and a number of units whose price is not yet fixed;;"
            "Orders;interview: product owner (session 1);agreed;class:CartItem")
rows.append("Cart update time;attribute;The moment of the last change of what a customer has put in a cart;;Orders;"
            "model: domain_v5;agreed;attribute:Cart.updated, attribute:Cart.total, attribute:CartItem.qty")
new["glossary.csv"] = "\n".join(rows) + "\n"
req = json.loads(base["requirements.json"])
for r in req["system_requirements"]:
    if r["id"] == "SR-01":
        r["trace"] = r["trace"] + ["class:Cart", "class:CartItem"]
new["requirements.json"] = json.dumps(req, ensure_ascii=False, indent=1) + "\n"
rule = """context Cart
inv C1_oneMerchantInCart:
    self.cartItem->collect(i | i.product.merchant)->asSet()->size() <= 1
"""
new["rules.ocl"] = (sub(base["rules.ocl"], "endpackage", rule + "\nendpackage") if "endpackage" in base["rules.ocl"]
                    else base["rules.ocl"] + "\n" + rule)

paths = {k: write("before_" + k, v) for k, v in base.items()}
UC = [P43 / "uc_v3_client.puml", P43 / "uc_v3_seller_courier.puml"]
rel = "../../../../chapters/ch05/code/p54/"


def relocate(text):
    r = json.loads(text)
    for k in ("domain", "state_machine", "ocl", "adr"):
        r["models"][k] = str((P54 / r["models"][k]).resolve())
    r["models"]["c4"] = [str((P54 / x).resolve()) for x in r["models"]["c4"]]
    return json.dumps(r, ensure_ascii=False)


def tool(name, *args):
    r = subprocess.run([sys.executable, str(ROOT / "tools" / name), *map(str, args)], capture_output=True, encoding="utf-8")
    return r.stdout if r.stdout else r.stderr


def state(files, label):
    import tempfile
    d = Path(tempfile.mkdtemp())
    for k, v in files.items():
        (d / k).write_text(v, encoding="utf-8")
    (d / "req_abs.json").write_text(relocate(files["requirements.json"]), encoding="utf-8")
    evo = tool("model_evolution.py", "check", "--domain", d / "domain.puml", "--sm", d / "order_states.puml", "--ocl",
               d / "rules.ocl", "--req", d / "req_abs.json", "--glossary", d / "glossary.csv",
               "--accepted", P54 / "inconsistency_log.txt")
    gl = tool("glossary_check.py", d / "glossary.csv", d / "req_abs.json", d / "uc_specs.md", d / "stories.feature",
              "--models", d / "domain.puml", d / "order_states.puml")
    dm = tool("check_domain_model.py", d / "domain.puml")
    print(f"== {label}")
    print("   check_domain_model: " + dm.strip().splitlines()[-1])
    print("   model_evolution:    " + evo.strip().splitlines()[-1])
    print("   glossary_check:     " + gl.strip().splitlines()[-1])
    for line in (evo + gl).splitlines():
        if line.startswith("      ") and not line.strip().startswith("[accepted"):
            print("      " + line.strip()[:140])
    return d


state(base, "step 0: base state (v4)")
state(dict(base, **{"domain.puml": new["domain.puml"]}), "step 1: only the domain model changed")
state(new, "step 2: the change propagated to the glossary, requirements and OCL")
for k, v in new.items():
    write(k, v)
for p in paths.values():
    p.unlink()
write("domain_v4_base.puml", base["domain.puml"])
print("== comparison of versions")
print(tool("model_evolution.py", "diff", OUT / "domain_v4_base.puml", OUT / "domain.puml").rstrip())
print("== scenario regression for both values of paymentMethod (with the precondition filter of preconditions.py)")
source = read(HERE / "preconditions.py")
scope = {"re": __import__("re")}
exec(source[source.index("def applicable("):source.index("for value in (")], scope)
for value in ("card", "cash"):
    for kind, f in (("uc", "uc_specs.md"), ("stories", "stories.feature")):
        text, dropped = scope["applicable"](new[f], value)
        target = Path(__import__("tempfile").mkdtemp()) / f
        target.write_text(text, encoding="utf-8")
        out = tool("spec_check.py", kind, target, P54 / "requirements_v5.json", OUT / "order_states.puml", *UC,
                   "--var", f"paymentMethod={value}")
        print(f"   {value:<8} {kind}: inapplicable removed {dropped}; " + "; ".join(x for x in out.splitlines() if x.startswith(("Execution", "Total", "Summary"))))
print("== changed artefacts (lines: added + removed)")
changed = 0
for k in base:
    n = sum(1 for l in difflib.unified_diff(base[k].splitlines(), new[k].splitlines(), lineterm="", n=0)
            if l[:1] in "+-" and not l.startswith(("+++", "---")))
    changed += bool(n)
    print(f"   {k:<20}{n:>4}")
print(f"   artefacts changed {changed} of {len(base)}")

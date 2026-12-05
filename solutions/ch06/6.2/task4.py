"""Exercise 6.2-4. The courier confirms the pickup before readiness: two ways in the contracts.

  python solutions/ch06/6.2/task4.py

(a) a flag Delivery.courierConfirmed and conditional effects (pickUpOrder is accepted in "preparing",
    markReady moves straight to "handedToCourier");
(b) rejection: contracts do not change, the courier repeats the confirmation after readiness.
"""
import difflib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P62 = ROOT / "chapters/ch06/code/p62"
OUT = HERE / "defer"
OUT.mkdir(exist_ok=True)
sys.stdout.reconfigure(encoding="utf-8")


def sub(text, old, new, count=1):
    assert text.count(old) == count, (old, text.count(old))
    return text.replace(old, new)


def write(name, text):
    (OUT / name).write_text(text, encoding="utf-8", newline="\n")
    return OUT / name


contracts = (P62 / "contracts_v2.ct").read_text(encoding="utf-8")
domain = (P62 / "domain_v5.puml").read_text(encoding="utf-8")

# ---------- (a) ----------
domain_a = sub(domain, "  actualTime : DateTime [0..1]\n}", "  actualTime : DateTime [0..1]\n  courierConfirmed : Boolean\n}")
a = sub(contracts, "    set d.plannedTime := inMinutes(45)\n",
        "    set d.plannedTime := inMinutes(45)\n    set d.courierConfirmed := false\n")
a = sub(a, """    set order.status := OrderStatus::ready
  post Q1_ready: order.status = OrderStatus::ready
""", """    if order.delivery.courierConfirmed:
      set order.status := OrderStatus::handedToCourier
    if not order.delivery.courierConfirmed:
      set order.status := OrderStatus::ready
  post Q1_readyOrHandedOver: if order.delivery.courierConfirmed then order.status = OrderStatus::handedToCourier else order.status = OrderStatus::ready endif
""")
a = sub(a, """  pre R1_ready: order.status = OrderStatus::ready
  pre R2_ownCourier""", """  pre R1_readyOrPreparing: order.status = OrderStatus::ready or order.status = OrderStatus::preparing
  pre R2_ownCourier""")
a = sub(a, """    set order.status := OrderStatus::handedToCourier
  post Q1_handedOver: order.status = OrderStatus::handedToCourier
""", """    let d := order.delivery
    if order.status = OrderStatus::preparing:
      set d.courierConfirmed := true
    if order.status = OrderStatus::ready:
      set order.status := OrderStatus::handedToCourier
  post Q1_handedOverOrDeferred: if order.status@pre = OrderStatus::ready then order.status = OrderStatus::handedToCourier else order.delivery.courierConfirmed endif
""")

card = json.loads((P62 / "s1_card.json").read_text(encoding="utf-8"))
pickup = next(s for s in card["segments"] if s["ssd"] == "ssd_uc7_8.puml")
ready_step, take = pickup["steps"]


def scenario(name, steps):
    sc = json.loads(json.dumps(card))
    at = next(i for i, s in enumerate(sc["segments"]) if s["ssd"] == "ssd_uc7_8.puml")
    sc["segments"][at]["steps"] = steps
    sc["title"] = name
    return write(name + ".json", json.dumps(sc, ensure_ascii=False, indent=1) + "\n")


early = dict(take)
refused = dict(take, expected="rejected: R1_ready")
sc_a = scenario("s10a_early_courier_flag", [early, ready_step])
sc_b = scenario("s10b_early_courier_reject", [refused, ready_step, take])
write("snapshot0.json", (P62 / "snapshot0.json").read_text(encoding="utf-8"))

ssd = (HERE / "ssd_uc7_8.puml").read_text(encoding="utf-8")
ssd = sub(ssd, "M -> S : markReady(order)\n",
          "opt UC7.1a: courier confirms before readiness\n  Cr -> S : pickUpOrder(order, courier, code)\nend\n"
          "M -> S : markReady(order)\n")
write("ssd_uc7_8.puml", ssd)


def check(model_text, contract_text, sc, tag):
    d, c = write(f"domain_{tag}.puml", model_text), write(f"contracts_{tag}.ct", contract_text)
    SSD = [P62 / f"ssd_uc{x}.puml" for x in ("1", "2", "4", "5")] + [HERE / "ssd_uc3_6.puml", OUT / "ssd_uc7_8.puml"]
    args = [sys.executable, "-I", ROOT / "tools/ssd_check.py", "--model", d, "--sm",
            ROOT / "chapters/ch05/code/p54/order_states_v5.puml", "--ocl", P62 / "delivery_v3.ocl", "--uc",
            ROOT / "chapters/ch04/code/p43/uc_v3_client.puml", ROOT / "chapters/ch04/code/p43/uc_v3_seller_courier.puml",
            "--specs", HERE / "uc_specs_v4.md", "--contracts", c, "--ssd", *SSD, "--scenario", sc]
    out = subprocess.run([str(x) for x in args], capture_output=True, encoding="utf-8").stdout
    write(f"report_{tag}.out.txt", out.replace(str(ROOT), "."))
    table = out[out.index("Scenario s10"):out.index("Findings:")]
    print("\n".join(x for x in table.splitlines() if any(k in x for k in ("Scenario", "pickUp", "markReady"))))
    print(out[out.index("Findings:"):].rstrip())


def changed(old, new):
    return sum(1 for l in difflib.unified_diff(old.splitlines(), new.splitlines(), lineterm="", n=0)
               if l[:1] in "+-" and not l.startswith(("+++", "---")))


print("===== (a) a flag and conditional effects")
check(domain_a, a, sc_a, "a")
print(f"changed lines: model {changed(domain, domain_a)}, contracts {changed(contracts, a)}")
print("===== (b) rejection and repeated confirmation")
check(domain, contracts, sc_b, "b")
print("changed lines: model 0, contracts 0")

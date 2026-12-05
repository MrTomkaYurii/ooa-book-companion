"""Exercises 8.1-1, 2, 3, 4, 6. Variants of design v2 and their check with the book's grasp_check.py.

  python solutions/ch08/8.1/grasp_tasks.py

The book's tool and design are unchanged: the .grasp variants are created by replacing lines in a copy, and the new
rule (exercise 4) is implemented here on top of the tool's functions.
"""
import collections
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P81 = ROOT / "chapters/ch08/code/p81"
sys.path.insert(0, str(P81))
import grasp_check as gc  # noqa: E402
from ssd_check import parse_contracts  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
V2 = (P81 / "design_v2_grasp.grasp").read_text(encoding="utf-8")


def write(name, text):
    path = HERE / name
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def sub(text, old, new, count=1):
    assert text.count(old) >= 1, old
    return text.replace(old, new, count)


def operation_block(text, op):
    start = text.index(f"operation {op}\n")
    end = text.find("\noperation ", start + 1)
    return start, len(text) if end < 0 else end + 1


def edit(text, op, old, new):
    start, end = operation_block(text, op)
    return text[:start] + sub(text[start:end], old, new) + text[end:]


def report(title, path, show=3):
    findings, metrics, owner, _ = gc.check(gc.Design(path))
    by = collections.Counter(f[0] for f in findings)
    print(f"-- {title} ({path.name}): " + ", ".join(f"{r} {by.get(r, 0)}" for r in ("K1", "R1", "C1", "E1", "V1")))
    print("   responsibilities: " + ", ".join(f"{k} {len(v)}" for k, v in sorted(owner.items(), key=lambda x: -len(x[1]))))
    for rule, op, _, message in findings[:show]:
        print(f"   [{rule}] {op}: {message}")
    return findings, metrics


def compare(a, b):
    old, new = gc.check(gc.Design(a))[1], gc.check(gc.Design(b))[1]
    for key in old:
        mark = "" if old[key] == new[key] else "  ← changed"
        print(f"   {key:48} {old[key]:>6} {new[key]:>6}{mark}")


BASE = P81 / "design_v2_grasp.grasp"

# ============================================================ 1. State polymorphism
print("===== Exercise 1. State classes (after the state machine of 6.3)")
STATE_OPS = {  # operation: (state class, new status or None if the status does not change)
    "paymentConfirmed": ("CreatedState", "paid"), "cancelUnpaid": ("CreatedState", "cancelled"),
    "acceptOrder": ("BeforeCookingState", "preparing"), "markReady": ("ExecutionState", "ready"),
    "pickUpOrder": ("ExecutionState", "handedToCourier"),
    "confirmDelivery": ("HandedToCourierState", "delivered"),
    "cancelOrder": ("BeforeCookingState", "cancelled"), "cancelByOperator": ("ExecutionState", "cancelled"),
}


def state_design(state_sets_status):
    text = V2
    classes = sorted({s for s, _ in STATE_OPS.values()}) + ["CancelledState", "DeliveredState"]
    text = sub(text, "class Clock «fabrication»\n",
               "class Clock «fabrication»\n" + "".join(f"class {c} «fabrication»\n" for c in classes))
    for op, (state, status) in STATE_OPS.items():
        start, end = operation_block(text, op)
        block = text[start:end]
        line = next(x for x in block.splitlines() if "[set Order.status]" in x)
        sender, rest = line.strip().split(" -> Order : ", 1)
        message = rest.split(" [")[0]
        name = message.split("(")[0]
        new = [f"  {sender} -> Order : {message}", f"  Order -> {state} : {name}(order)"]
        if state_sets_status:
            new.append(f"  Order -> {state} : setStatus({status}) [set Order.status]")
        else:
            new.append(f"  {state} -> Order : changeState({status}) [set Order.status]")
        text = text[:start] + block.replace(line, "\n".join(new)) + text[end:]
    return text


a = write("design_v3_state.grasp", state_design(False))
b = write("design_v3_state_sets_status.grasp", state_design(True))
report("the state decides, Order changes the status", a)
print("   comparison with v2:")
compare(BASE, a)
report('alternative: the state object "sets" the status', b, show=2)

# ============================================================ 2. Factory
print("===== Exercise 2. OrderFactory")
text = sub(V2, "class Clock «fabrication»\n", "class Clock «fabrication»\nclass OrderFactory «fabrication»\n")
text = edit(text, "placeOrder", "CheckoutController -> Customer : place(",
            "CheckoutController -> OrderFactory : place(customer, ")
text = edit(text, "placeOrder", "  Customer -> Order : «create»", "  OrderFactory -> Order : «create»")
factory = write("design_v2_factory.grasp", text)
report("factory instead of Customer", factory)
compare(BASE, factory)
text = edit(text, "placeOrder",
            "[create Order; link Order.customer, Order.merchant; set Order.paymentMethod, Order.status]",
            "[create Order]\n  OrderFactory -> OrderFactory : fill(o) [link Order.customer, "
            "Order.merchant; set Order.paymentMethod, Order.status]")
report("the factory itself fills the new order", write("design_v2_factory_fills.grasp", text), show=6)

# ============================================================ 3. Courier dispatcher
print("===== Exercise 3. Choosing the nearest free courier")
ct = gc.CT.read_text(encoding="utf-8")
start = ct.index("operation acceptOrder(")
end = ct.index("\nend", start)
block = ct[start:end]
block = sub(block, "changes: Order.status", "changes: Order.status, Delivery.courier")
block = sub(block, "    set order.status := OrderStatus::preparing",
            "    set order.status := OrderStatus::preparing\n"
            "    let d := order.delivery\n"
            "    let k := Courier.allInstances()->select(x | x.deliveries->forAll(m | m.actualTime <> null))"
            "->sortedBy(x | x.distanceTo(order.merchant.address))->first()\n"
            "    link d.courier := k")
block = sub(block, "  post Q2_noCourier: order.delivery.courier = null",
            "  post Q2_courierAssigned: order.delivery.courier <> null")
new_ct = write("contracts_v6_dispatch.ct", ct[:start] + block + ct[end:])
_, contracts, _ = parse_contracts(str(new_ct))
before = {c.name: gc.duties(c) for c in gc.CONTRACTS}
after = {c.name: gc.duties(c) for c in contracts}
print(f"   duties of acceptOrder before: {[gc.fmt(d) for d in before['acceptOrder']]}")
print(f"   after: {[gc.fmt(d) for d in after['acceptOrder']]}")
original = gc.CONTRACTS
gc.CONTRACTS = contracts
DECL = "class Clock «fabrication»\nclass CourierDispatcher «fabrication»\nclass CourierRepository «repository»\n"
OLD = "  KitchenController -> Order : accept() [set Order.status]"
returns = OLD + """
  KitchenController -> CourierDispatcher : nearestFree(order)
  CourierDispatcher -> CourierRepository : free()
  KitchenController -> Order : assignCourier(courier)
  Order -> Delivery : assign(courier) [link Delivery.courier]"""
assigns = OLD + """
  KitchenController -> CourierDispatcher : assignNearest(order)
  CourierDispatcher -> CourierRepository : free()
  CourierDispatcher -> CourierDispatcher : linkCourier(courier) [link Delivery.courier]"""
for title, name, steps in (("the dispatcher chooses, Delivery creates the link", "design_v2_dispatch.grasp", returns),
                           ("the dispatcher creates the link itself", "design_v2_dispatch_links.grasp", assigns)):
    text = edit(sub(V2, "class Clock «fabrication»\n", DECL), "acceptOrder", OLD, steps)
    report(title, write(name, text), show=4)
gc.CONTRACTS = original

# ============================================================ 4. Precondition checks
print("===== Exercise 4. Rules R2 and E2 for preconditions")


def owners(contract, ast):
    """Classes whose ATTRIBUTES the condition reads (navigation through roles alone does not determine an owner)."""
    env = {}
    for name, kind in contract.params:
        env[name] = "CartItem" if "Tuple" in kind or "Sequence" in kind else kind
    found = set()

    def walk(node, scope):
        if not isinstance(node, tuple):
            return None
        kind = node[0]
        if kind == "var":
            return scope.get(node[1])
        if kind == "nav":
            base, name = walk(node[1], scope), node[2]
            if base == "CartItem":
                return {"product": "Product", "qty": None}.get(name)
            if base in gc.DOM["datatypes"]:
                return None
            if (base, name) in gc.MODEL.roles:
                return gc.MODEL.roles[(base, name)][3]
            if (base, name) in gc.DEFS:
                found.add(base)
                return None
            attribute = gc.MODEL.attrs(base).get(name) if base else None
            if attribute:
                found.add(base)
                return attribute["type"]
            return None
        if kind == "iter":
            inner = walk(node[1], scope)
            walk(node[4], {**scope, (node[3] or "_it"): inner})
            return inner if node[2] in ("select", "reject", "any") else None
        result = None
        for child in node[1:]:
            for item in (child if isinstance(child, list) else [child]):
                value = walk(item, scope) if isinstance(item, tuple) else None
                result = result or value
        return result if kind == "coll" else None

    walk(ast, env)
    return found


def check_preconditions(path, only=None):
    design = gc.Design(path)
    contracts = {c.name: c for c in gc.CONTRACTS}
    findings = []
    total = 0
    for op, steps in design.ops.items():
        if only and op not in only:
            continue
        assigned = {cls: step["to"] for step in steps for kind, cls, _ in step["duties"] if kind == "check"}
        for name, ast, _, _ in contracts[op].pre:
            total += 1
            who = assigned.get(name)
            data = owners(contracts[op], ast)
            if who is None:
                findings.append(("R2", op, name, f"the check is not assigned (data: {', '.join(sorted(data)) or 'parameters only'})"))
            elif data and who not in data:
                findings.append(("E2", op, name, f"checked by {who}, but the data is in {', '.join(sorted(data))}"))
    return total, findings


total, found = check_preconditions(BASE)
by = collections.Counter(f[0] for f in found)
print(f"   v2: preconditions {total}; R2 {by.get('R2', 0)}, E2 {by.get('E2', 0)}")
OP = {"placeOrder"}
STATUS_CHECKS = "check R1_notEmpty, R2_oneMerchant, R3_positiveQty"
anchor = "  CheckoutController -> Customer : place(merchant, items, address, paymentMethod)\n"
for variant, who in (("Merchant", "Merchant"), ("Order", "Order"), ("Customer", "Customer")):
    if who == "Order":
        line = anchor + "  Customer -> Order : checkMinimumAmount(items) [check R4_minOrder]\n"
    elif who == "Customer":
        line = anchor.rstrip("\n") + " [check R4_minOrder]\n"
    else:
        line = anchor + "  Customer -> Merchant : checkMinimumAmount(items) [check R4_minOrder]\n"
    path = write(f"design_v2_p4_{variant}.grasp", edit(V2, "placeOrder", anchor, line))
    _, found = check_preconditions(path, OP)
    p4 = [f for f in found if f[2] == "R4_minOrder"]
    findings = gc.check(gc.Design(path))[0]
    print(f"   R4 checked by {variant:9}: {'no R2/E2 violations' if not p4 else p4[0][0] + ' — ' + p4[0][3]}; "
          f"K1–V1 violations: {len(findings)}")
path = write("design_v2_p4_Merchant_from_controller.grasp", edit(
    V2, "placeOrder", anchor,
    "  CheckoutController -> Merchant : checkMinimumAmount(items) [check R4_minOrder]\n" + anchor))
p4 = [f for f in check_preconditions(path, OP)[1] if f[2] == "R4_minOrder"]
print(f"   R4 checked by Merchant, called by the controller: {'no R2/E2 violations' if not p4 else p4[0][3]}; "
      f"K1–V1 violations: {len(gc.check(gc.Design(path))[0])}")
for message in (f for f in gc.check(gc.Design(HERE / "design_v2_p4_Merchant.grasp"))[0]):
    print(f"   variant \"Customer → Merchant\": [{message[0]}] {message[3]}")
print("   data of each precondition of order placement: "
      + "; ".join(f"{n}: {', '.join(sorted(owners(c, a))) or 'parameters only'}"
                  for c in gc.CONTRACTS if c.name in OP for n, a, _, _ in c.pre))

# ============================================================ 6. Diagrams and DCD
print("===== Exercise 6. Design diagrams and comparison with the model")
out = HERE / "puml"
out.mkdir(exist_ok=True)
design = gc.Design(BASE)
for op in design.ops:
    (out / f"{op}.puml").write_text(gc.puml_sequence(design, op, op), encoding="utf-8", newline="\n")
dcd = gc.puml_dcd(design, "dcd_v2")
(out / "dcd_v2.puml").write_text(dcd, encoding="utf-8", newline="\n")
print(f"   sequence diagrams {len(design.ops)}, plus the design class diagram")
pairs = {(s["from"], s["to"]) for steps in design.ops.values() for s in steps if s["from"] not in ("System", s["to"])}
domain = set(gc.DOM["classes"])
used = collections.Counter()
for association in gc.DOM["assocs"]:
    x, y = association["a"], association["b"]
    forward, backward = (x, y) in pairs, (y, x) in pairs
    state = "both directions" if forward and backward else f"{x} → {y}" if forward else f"{y} → {x}" if backward else "no messages"
    used["both" if forward and backward else "one direction" if forward or backward else "none"] += 1
    print(f"   {x} — {y}: {state}")
print(f"   model associations {len(gc.DOM['assocs'])}: {dict(used)}")
dependencies = sorted((a, b) for a, b in pairs if not (gc.assoc(a, b) or gc.assoc(b, a)))
print(f"   dependencies without an association in the model: {len(dependencies)}: " + ", ".join(f"{a} ⇢ {b}" for a, b in dependencies))
both = sorted({tuple(sorted(p)) for p in pairs if p[::-1] in pairs})
print(f"   pairs with messages both ways (puml_dcd draws only one arrow): {len(both)} {both}")

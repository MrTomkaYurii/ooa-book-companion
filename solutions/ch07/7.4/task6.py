"""Exercise 7.4-6. Three new business rules: generation, snapshots, review, repeated validation of the snapshot space.

The v6 model is extended with the attribute Product.weight (kg). The answers about the snapshots ("admissible or not")
are written in CASES before the model is run; they were given by the solver in the role of the analyst, not by a
customer. The prompt is strategy P of section 7.4 (full model), qwen3:14b, seeds 1-3.
"""
import contextlib
import copy
import io
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for p in ("chapters/ch07/code/p73", "chapters/ch07/code/p74", "tools", "solutions/common"):
    sys.path.insert(0, str(ROOT / p))
import llm  # noqa: E402
import model_validate as mv  # noqa: E402
import ocl_llm as L  # noqa: E402
from ssd_check import ocl_parse  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding="utf-8")

RULES = {
    "BR1": ("Order", "If the courier of the delivery moves by bicycle, the total weight of the order goods "
            "(product weight multiplied by quantity) does not exceed 3 kg.",
            "self.delivery.courier <> null and self.delivery.courier.transport = VehicleType::bicycle implies "
            "self.items->collect(i | i.product.weight * i.qty)->sum() <= 3"),
    "BR2": ("Order", "An order contains at most 20 units of goods (the sum of quantities of all lines).",
            "self.items->collect(i | i.qty)->sum() <= 20"),
    "BR3": ("Customer", "A customer has at most three unfinished orders; delivered and cancelled orders are finished.",
            "self.order->select(o | o.status <> OrderStatus::delivered and "
            "o.status <> OrderStatus::cancelled)->size() <= 3"),
}

DOMAIN = Path(mv.DOMAIN).read_text(encoding="utf-8").replace("class Product {", "class Product {\n  weight : Real")
TMP = Path(tempfile.mkdtemp())
(TMP / "domain.puml").write_text(DOMAIN, encoding="utf-8")
mv.DOMAIN = TMP / "domain.puml"
for oid, w in (("prod1", 0.8), ("prod2", 0.5), ("prod3", 1.2)):
    mv.SNAP0["objects"][oid]["weight"] = w
BASE_OCL = Path(mv.OCL).read_text(encoding="utf-8")


def invariants(text):
    body = llm.code_block(text.replace("<OCL>", "```ocl\n").replace("</OCL>", "\n```"))
    import re
    m = re.search(r"inv[^:\n]*:(?!:)(.*)", re.sub(r"--.*", "", body), re.S)
    return (m.group(1) if m else body).strip()


def space(rule_id=None, expr=None):
    """Run the space command with an additional invariant; return the report."""
    text = BASE_OCL
    if rule_id:
        text += f"\ncontext {RULES[rule_id][0]}\ninv {rule_id}_new: {expr}\n"
    (TMP / "m.ocl").write_text(text, encoding="utf-8")
    mv.OCL = TMP / "m.ocl"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mv.cmd_space(None)
    return buf.getvalue()


def order(courier=None, qty=(1, 1), status="preparing", others=()):
    """Snapshot with one order; others - statuses of the other orders of the same customer."""
    def f(o, links):
        o["oi1"]["qty"], o["oi2"]["qty"] = qty
        for i, st in enumerate(others, 2):
            mv.second_order(f"O-{i:04}", f"{7000 + i}")(o, links)
            for old in ("o2", "oi3", "dlv2"):
                new = f"{old}_{i}"
                o[new] = o.pop(old)
                links[:] = [[new if x == old else x for x in ln] for ln in links]
            o[f"o2_{i}"]["status"] = st
    return mv.order_snapshot(status, "cash", courier, None, "none", "12:45", f)


# (description, snapshot, admissible?) - weight: pizza 0.8 kg, lemonade 0.5 kg; cr1 - bicycle, cr2 - car
CASES = {
    "BR1": [("bicycle, 1.3 kg", order("cr1"), True), ("bicycle, 2.9 kg", order("cr1", (3, 1)), True),
            ("bicycle, 3.4 kg", order("cr1", (3, 2)), False), ("car, 3.4 kg", order("cr2", (3, 2)), True),
            ("no courier, 3.4 kg", order(None, (3, 2)), True)],
    "BR2": [("2 units", order(), True), ("exactly 20", order(qty=(10, 10)), True),
            ("21 units", order(qty=(11, 10)), False)],
    "BR3": [("1 unfinished", order(), True), ("exactly 3", order(others=["created"] * 2), True),
            ("4 unfinished", order(others=["created"] * 3), False),
            ("3 unfinished and 2 finished", order(others=["created", "created", "delivered", "cancelled"]), True)],
}


def verdicts(rid, expr):
    """Does the candidate agree with the answers on all snapshots of the rule."""
    model, _, _ = mv.load()
    try:
        ast = ocl_parse(expr)
    except Exception:
        return "does not parse"
    got = []
    for _, snap, _ in CASES[rid]:
        w = mv.World(model, snap, mv.CLOCK0, 5)
        w.__class__ = L.OracleWorld
        got.append(L.holds(RULES[rid][0], ast, w))
    if "E" in got:
        return f"not evaluable on {got.count('E')} of {len(got)} snapshots"
    bad = [d for (d, _, ok), v in zip(CASES[rid], got) if ok != v]
    return "all snapshots agree" if not bad else "divergence: " + "; ".join(bad)


def main():
    print("Repeated validation of the space with the three reference rules")
    text = BASE_OCL + "".join(f"\ncontext {c}\ninv {k}_new: {e}\n" for k, (c, _, e) in RULES.items())
    (TMP / "m.ocl").write_text(text, encoding="utf-8")
    mv.OCL = TMP / "m.ocl"
    mv.cmd_space(None)
    print("\nSnapshots with answers (reference expressions)")
    for rid in RULES:
        print(f"  {rid}: {verdicts(rid, RULES[rid][2])}")
    model_text = L.model_text().replace("class Product {", "class Product {\n  weight : Real")
    for rid, (ctx, spec, ref) in RULES.items():
        prompt = (f"Class model (PlantUML):\n{model_text}\n\nRequirement: {spec}\n\n"
                  f"Write one OCL 2.4 invariant with the context {ctx} in an ```ocl``` block:\ncontext {ctx}\ninv {rid}: ...\n"
                  "Use the role names of the model; write enumeration literals as Enumeration::literal.")
        for seed in (1, 2, 3):
            ans = llm.ask(HERE, f"task6-{rid}-s{seed}", prompt, seed=seed, num_predict=500)["content"]
            print(f"\n{rid}, seed {seed}: {' '.join(invariants(ans).split())}")
            print(f"   -> {verdicts(rid, invariants(ans))}")


main()

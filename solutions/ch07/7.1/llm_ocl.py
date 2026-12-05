"""Exercise 7.1-6. OCL invariants from an LLM for three business rules.

  python solutions/ch07/7.1/llm_ocl.py   (answers in runs/)

Two oracles:
  1. type checking with Eclipse OCL (the book's OclTypeCheck.java, typed model);
  2. check of content: the model's invariant is evaluated on the snapshots of the v6 space (model_validate.py) and
     compared with the reference invariant of the book (B7, Cr1, G1). For Cr1 a snapshot is added in which the courier's
     second delivery is already finished.
"""
import itertools
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "solutions/common"))
sys.path.insert(0, str(ROOT / "chapters/ch07/code/p73"))
sys.stdout.reconfigure(encoding="utf-8")
from javarun import run  # noqa: E402
from llm import ask  # noqa: E402
from ocl_fix import fix  # noqa: E402
import model_validate as mv  # noqa: E402
from ssd_check import World, load_ocl  # noqa: E402
from ocl_mini import Evaluator, OclError  # noqa: E402

P71 = ROOT / "chapters/ch07/code/p71"
MODEL_TEXT = (ROOT / "chapters/ch07/code/p72/domain_v6.puml").read_text(encoding="utf-8")
RULES = [
    ("R1", "All prices of order items and all payments of the order are expressed in the currency of the merchant's "
           "minimum order.", "B7_oneCurrency"),
    ("R2", "A courier cannot have more than one unfinished delivery (a delivery is unfinished until the actual time is "
           "recorded).", "Cr1_atMostOneActive"),
    ("R3", "If an order is paid in cash, it has no payments until it is delivered.", "G1_cashNoPaymentBeforeHandover"),
]
PROMPT = f"""Below is a domain model (PlantUML). Write OCL 2.4 invariants for three business rules.
Association roles are named after the classes with a lower-case first letter: customer, order, merchant, items, product,
products, payments, delivery, deliveries, courier. Write enumeration literals qualified, for example
OrderStatus::created. Each invariant as a separate block:
context <Class>
inv R<number>: <expression>
Answer with the three invariants only in a single ``` block.

{MODEL_TEXT}
Rules:
""" + "\n".join(f"{code}. {text}" for code, text, _ in RULES)


def parse(answer):
    body = "\n".join(re.findall(r"```[A-Za-z]*[ \t]*\r?\n(.*?)```", answer, re.S)) or answer
    body = re.sub(r"--[^\n]*", "", re.sub(r"(?m)^\s*(end)?package.*$", "", body))
    out = {}
    for block in re.split(r"(?m)^\s*context\s+", body)[1:]:
        head = re.match(r"(\S+)", block).group(1)
        for part in re.split(r"(?=\binv\s)", block)[1:]:
            m = re.match(r"inv\s+(R\d)[^:]*:(.*)", part, re.S)
            if m:
                out[m.group(1)] = (head.split("::")[0], " ".join(m.group(2).split()))
    return out


def snapshots():
    out = []
    for combo in itertools.product(*mv.DIMS.values()):
        p = dict(zip(mv.DIMS, combo))
        out.append(mv.order_snapshot(p["status"], p["method"], p["courier"], p["actualTime"], p["payments"],
                                     p["plannedTime"]))
    for pert in mv.PERTURB.values():
        base, f = pert if isinstance(pert, tuple) else (mv.BASE, pert)
        out.append(mv.order_snapshot(*base.values(), extra=f))

    def finished(o, links):
        mv.busy_courier(o, links)
        o["dlv9"]["actualTime"] = mv.t("12:20")
        o["o9"]["status"] = "delivered"

    out.append(mv.order_snapshot(*mv.BASE.values(), extra=finished))
    return out


def two_orders():
    """Two INDEPENDENT valid orders: the first is the base one of the space, the second is paid online at another
    merchant. In the second variant that merchant works in EUR (prices and payment of the second order are in EUR)."""
    out = []
    for currency in ("UAH", "EUR"):
        def add(o, links, currency=currency):
            o["pr2"]["minOrder"] = mv.money(300, currency)
            o["prod3"]["price"] = mv.money(420, currency)
            o["o2"] = {"class": "Order", "code": {"value": "7300"}, "number": "O-0002",
                       "createdAt": mv.t("12:05"), "paymentMethod": "card", "status": "paid"}
            o["oi3"] = {"class": "OrderItem", "qty": 1, "price": mv.money(420, currency)}
            o["dlv2"] = {"class": "Delivery", "address": {"city": "Kyiv", "street": "Khreshchatyk", "building": "1"},
                         "plannedTime": mv.t("12:50")}
            o["pay9"] = {"class": "Payment", "kind": "payment", "amount": mv.money(420, currency), "time": mv.t("12:10")}
            links += [["o2", "customer", "c1"], ["o2", "merchant", "pr2"], ["o2", "items", "oi3"],
                      ["oi3", "product", "prod3"], ["o2", "delivery", "dlv2"], ["o2", "payments", "pay9"]]
        out.append(mv.order_snapshot(*mv.BASE.values(), extra=add))
    return out


def holds(model, snapshot, name):
    """True: the invariant holds for all objects, False: violated, None: cannot be evaluated."""
    world = World(model, snapshot, mv.CLOCK0, 5)
    cls, _, ast, _ = next(i for i in model.invs if i[1] == name)
    ok = True
    for ref in world.all_instances(cls):
        try:
            ok = bool(Evaluator(world).ev(ast, {"self": ref})) and ok
        except (OclError, TypeError, KeyError, AttributeError):
            return None
    return ok


def evaluate(book, cases, truth, found, tag):
    pairs = two_orders()
    jobs = "\n====\n".join(f"# {code}\ncontext {cls}\ninv {code}: {expr}" for code, (cls, expr) in sorted(found.items()))
    job_file = HERE / "runs" / f"{tag}.jobs.txt"
    job_file.write_text(jobs + "\n", encoding="utf-8", newline="\n")
    status, out, err = run([P71 / "OclTypeCheck.java"], [P71 / "domain_v5_typed.ecore", job_file])
    verdicts = re.findall(r"(?m)^(YES|ERR)\s+(R\d)[^\n]*(?:\n      ([^\n]*))?", out)
    types = {code: (v, message) for v, code, message in verdicts}
    for code, text, ref in RULES:
        if code not in found:
            print(f"   {code}: no invariant")
            continue
        cls, expr = found[code]
        print(f"   {code} [context {cls}] {expr[:230]}")
        verdict, message = types.get(code, ("?", (err or out)[-200:]))
        print(f"      types (Eclipse OCL): {'no errors' if verdict == 'YES' else 'ERROR ' + message[:200]}")
        ocl = Path(tempfile.mkdtemp()) / "llm.ocl"
        ocl.write_text(f"package delivery\ncontext {cls}\ninv {code}: {expr}\nendpackage\n", encoding="utf-8")
        model, _, _ = mv.load()
        try:
            load_ocl(ocl, model)
        except Exception as ex:
            print(f"      content: ocl_mini could not parse the expression ({str(ex)[:120]})")
            continue
        values = [holds(model, s, code) for s in cases]
        undefined = sum(v is None for v in values)
        missed = sum(t is False and v is True for t, v in zip(truth[code], values))
        false_alarm = sum(t is True and v is False for t, v in zip(truth[code], values))
        equal = undefined == 0 and missed == 0 and false_alarm == 0
        print(f"      content on {len(cases)} snapshots: missed violations {missed}, false violations {false_alarm}, "
              f"not evaluated {undefined} -> {'matches ' + ref if equal else 'DIFFERS from ' + ref} "
              f"(violations by the reference {sum(t is False for t in truth[code])})")
        assert all(holds(book, s, ref) for s in pairs), "the two-order snapshots must be valid"
        wrong = sum(holds(model, s, code) is not True for s in pairs)
        print(f"      two independent orders ({len(pairs)} valid snapshots): false violations {wrong}"
              + ("  <- the snapshot space did not see this" if wrong and equal else ""))


def main():
    book, _, _ = mv.load()
    cases = snapshots()
    truth = {code: [holds(book, s, ref) for s in cases] for code, _, ref in RULES}
    (HERE / "runs").mkdir(exist_ok=True)
    for seed in (1, 2, 3):
        record = ask(HERE, f"ocl_s{seed}", PROMPT, seed=seed, num_predict=2000)
        found = parse(record["content"])
        print(f"== run {seed} ({record['eval_count']} tokens, {record['done_reason']}): invariants {len(found)}")
        evaluate(book, cases, truth, found, f"ocl_s{seed}")
        fixed = {code: (cls, fix(expr)) for code, (cls, expr) in found.items()}
        if fixed != found:
            print("   -- after fixing the syntax only")
            evaluate(book, cases, truth, fixed, f"ocl_s{seed}.fixed")


if __name__ == "__main__":
    main()

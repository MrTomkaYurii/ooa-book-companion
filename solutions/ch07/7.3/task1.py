"""Exercise 7.3-1. The operation partialRefund and re-validation of the model.

  python solutions/ch07/7.3/task1.py

The functions space and explore are taken from chapters/ch07/code/p73/model_validate.py unchanged; only the
data (payment patterns, candidate calls) and the model files are extended. Three steps:
  v7   — the model of the book (reproduction);
  v8a  — the operation is added and P3 weakened, the rest is unchanged;
  v8   — cancelByOperator refunds not the whole amount but the remainder.
"""
import ast
import contextlib
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P73 = ROOT / "chapters/ch07/code/p73"
sys.path.insert(0, str(P73))
import model_validate as mv  # noqa: E402
from ocl_mini import Ref  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
BOOK_FILE = mv.__file__


def sub(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def write(path, text):
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


P3_OLD = "    self.payments->exists(p | p.kind = PaymentKind::refund) implies self.status = OrderStatus::cancelled\n"
P3_NEW = ("    self.payments->exists(p | p.kind = PaymentKind::refund)\n"
          "      implies (self.status <> OrderStatus::created and self.status <> OrderStatus::paid)\n")
OPERATION = """
operation partialRefund(order : Order, amount : Real)
  use case: UC12 (partial refund)
  actor: Support operator
  changes: Payment
  pre R1_preparing: order.status = OrderStatus::preparing
  pre R2_positiveAmount: amount > 0
  pre R3_belowRemainder: amount < order.payments->select(p | p.kind = PaymentKind::payment)->collect(p | p.amount.total)->sum() - order.payments->select(p | p.kind = PaymentKind::refund)->collect(p | p.amount.total)->sum()
  effect:
    create p : Payment
    set p.kind := PaymentKind::refund
    set p.amount := money(amount, order.merchant.minOrder.currency)
    set p.time := now()
    link order.payments += p
  post Q1_balanceReduced: order.payments->select(p | p.kind = PaymentKind::refund)->collect(p | p.amount.total)->sum() = order.payments@pre->select(p | p.kind = PaymentKind::refund)->collect(p | p.amount.total)->sum() + amount
end
"""
FULL_REFUND = ("    if order.payments->notEmpty():\n      create p : Payment\n      set p.kind := PaymentKind::refund\n"
               "      set p.amount := money(order.totalValue, order.merchant.minOrder.currency)\n")
REST = FULL_REFUND.replace(
    "money(order.totalValue,",
    "money(order.totalValue - order.payments->select(x | x.kind = PaymentKind::refund and x <> p)"
    "->collect(x | x.amount.total)->sum(),")

BOOK_PAYMENTS = list(mv.DIMS["payments"])
mv.PAYMENTS.update({
    "payment+partial": [("payment", 225, "UAH"), ("refund", 100, "UAH")],
    "payment+partial×2": [("payment", 225, "UAH"), ("refund", 100, "UAH"), ("refund", 100, "UAH")],
    "payment+partial+remainder": [("payment", 225, "UAH"), ("refund", 100, "UAH"), ("refund", 125, "UAH")],
    "payment+partial×2+remainder": [("payment", 225, "UAH"), ("refund", 100, "UAH"), ("refund", 100, "UAH"),
                                    ("refund", 25, "UAH")],
    "payment+above payment": [("payment", 225, "UAH"), ("refund", 100, "UAH"), ("refund", 225, "UAH")],
})
_calls, _abstract = mv.calls, mv.abstract
NAMES = {str(sorted((k, a) for k, a, _ in items)): name for name, items in mv.PAYMENTS.items() if "EUR" not in name}


def abstract(w, oid="o1"):
    """Like mv.abstract, but new payment sets get the names of the space patterns."""
    key = _abstract(w, oid)
    return key and key[:4] + (NAMES.get(key[4], key[4]),)


mv.abstract = abstract


def calls(w):
    z = Ref("o1")
    return _calls(w) + [("partialRefund", {"order": z, "amount": x}) for x in (100, 0, 225)]


def validate(folder, ocl, ct, extended):
    folder.mkdir(exist_ok=True)
    mv.VERSIONS["x"] = (ocl, ct)
    mv.OCL, mv.CT = mv.VERSIONS["x"]
    # cmd_explore looks for space_<version>.json next to the module file: point it to the solution folder
    space_name = "space_v7.json" if ocl == mv.VERSIONS["v7"][0] else "space_v6.json"
    mv.__file__ = str(folder / "model_validate.py")
    mv.calls = calls if extended else _calls
    mv.DIMS["payments"] = list(mv.PAYMENTS) if extended else BOOK_PAYMENTS
    out = {}
    for name, command, js in (("space", mv.cmd_space, folder / space_name),
                              ("explore", mv.cmd_explore, folder / "explore.json")):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            command(str(js))
        out[name] = write(folder / f"{name}.txt", buffer.getvalue()).read_text(encoding="utf-8")
    mv.__file__ = BOOK_FILE
    loaded = [json.loads((folder / n).read_text(encoding="utf-8")) for n in (space_name, "explore.json")]
    for n in (space_name, "explore.json"):          # large intermediate files; the text reports remain
        (folder / n).unlink()
    return (out, *loaded)


def digest(title, result):
    out, space, found = result
    print(f"===== {title}")
    print("   " + out["space"].splitlines()[0])
    alone = [x.strip() for x in out["space"].splitlines() if "NOT INDEPENDENT" in x]
    print("   independence not shown: " + (", ".join(x.split()[0] for x in alone) or "—"))
    line = next(x for x in out["space"].splitlines() if x.strip().startswith("P1_refundNotAbovePayment"))
    print("   " + " ".join(line.split()))
    print("   " + out["explore"].splitlines()[0])
    for x in out["explore"].splitlines():
        if x.startswith(("Valid snapshots of the space", "Reachable but invalid")):
            print("   " + x[:600])
    tail = out["explore"].split("Valid but unreachable:")[1].strip().splitlines()
    groups = {}
    for x in tail:
        if x.strip().startswith("("):
            status, method, courier, actual, pays = ast.literal_eval(x.strip())
            groups.setdefault(pays, set()).add(f"{status} ({method})")
    print(f"   valid but unreachable: {sum(x.strip().startswith('(') for x in tail)}")
    for pays, states in sorted(groups.items()):
        print(f"      payments \"{pays}\": " + ", ".join(sorted(states)))
    notes = sorted({(e["operation"], tuple(e["from"]), n) for e in found["transitions"] for n in e["findings"]}, key=str)
    print(f"   distinct findings (operation, state, text): {len(notes)}")
    for op, state, note in notes[:8]:
        print(f"   finding: {op} from state {state}: {note}")
    return {tuple(s) for s in found["states"]}


base_ocl = (P73 / "delivery_v7.ocl").read_text(encoding="utf-8")
base_ct = (P73 / "contracts_v6.ct").read_text(encoding="utf-8").rstrip("\n") + "\n"
ocl8 = write(HERE / "delivery_v8.ocl", sub(base_ocl, P3_OLD, P3_NEW))
ct8a = write(HERE / "contracts_v7a.ct", base_ct + OPERATION)
ct8 = write(HERE / "contracts_v7.ct", sub(base_ct, FULL_REFUND, REST) + OPERATION)

PAYS = "self.payments->select(p | p.kind = PaymentKind::{})->collect(p | p.amount.total)->sum()"
NEW_INVARIANTS = f"""
context Order
inv G10_notCancelledKeepsBalance:
    (self.status <> OrderStatus::cancelled and self.payments->exists(p | p.kind = PaymentKind::refund))
      implies {PAYS.format("refund")} < {PAYS.format("payment")}
inv G11_cashWithoutRefunds:
    self.paymentMethod = PaymentMethod::cash
      implies not self.payments->exists(p | p.kind = PaymentKind::refund)
"""
ocl9 = write(HERE / "delivery_v9.ocl", sub(ocl8.read_text(encoding="utf-8"), "endpackage", NEW_INVARIANTS + "\nendpackage"))

s7 = digest("v7 (book)", validate(HERE / "v7", P73 / "delivery_v7.ocl", P73 / "contracts_v6.ct", False))
digest("v8a: new operation + weakened P3", validate(HERE / "v8a", ocl8, ct8a, True))
s8 = digest("v8: cancelByOperator refunds the remainder", validate(HERE / "v8", ocl8, ct8, True))
digest("v9: v8 + G10, G11 (candidates from unreachable states)", validate(HERE / "v9", ocl9, ct8, True))
print(f"new reachable states of v8 compared with v7: {len(s8 - s7)}")
for state in sorted(s8 - s7, key=str):
    print("  ", state)

"""Section 7.2. Analysis of contract strength by mutating effects.

  python -I chapters/ch07/code/p72/contract_strength.py <contracts.ct> <delivery.ocl> [--json out.json]

Three mutation operators on effects: DE — deletion of an action (for “if”/“for” together with the nested actions);
RV — replacement of the assigned value with another value of the same type; ED — an extra action changing what the
operation must not change (checks the frame conditions). A mutant is checked by ssd_check.py on the same scenarios.
A mutant is “detected” if at least one new finding appears, and is classified by the rules that detected it:
  ST — static contract rules (CO1–CO4, CO9),
  CO5 — postcondition of the same operation,
  CO6 — invariant or multiplicity after the operation,
  CO7 — precondition of the next scenario step,
  CO8 — state machine,
  CO10 — frame of the operation (“changes:”), i.e. a change of what the operation must not change.
A “surviving” mutant means that no check notices the change of the effect — the contract is weak.
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
P72 = Path(__file__).resolve().parent
SM = ROOT / "chapters/ch05/code/p54/order_states_v5.puml"
SSD = sorted((ROOT / "chapters/ch06/code/p62").glob("ssd_uc*.puml"))
SCEN = sorted(P72.glob("s[0-9]_*.json"))
MODEL = P72 / "domain_v6.puml"
STATIC = {"CO1", "CO2", "CO3", "CO4", "CO9"}


def run(ct, ocl):
    with tempfile.TemporaryDirectory() as td:
        js = Path(td) / "s.json"
        subprocess.run([sys.executable, "-I", str(ROOT / "tools/ssd_check.py"), "--model", str(MODEL), "--sm", str(SM),
                        "--ocl", str(ocl), "--contracts", str(ct), "--ssd", *map(str, SSD),
                        "--scenario", *map(str, SCEN), "--json", str(js)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=False)
        if not js.exists():
            return {("FAILURE", "", 0, "")}
        d = json.loads(js.read_text(encoding="utf-8"))
    return {(f["rule"], f["file"], f["line"], f["message"]) for f in d["findings"]}


def effect_actions(lines):
    """Returns [(operation, first_index, last_index, text)] for the actions of effects."""
    out, op, in_eff, base = [], None, False, 0
    for i, ln in enumerate(lines):
        m = re.match(r"operation\s+(\S+?)\(", ln)
        if m:
            op, in_eff = m.group(1), False
            continue
        if ln.strip() == "effect:":
            in_eff, base = True, len(ln) - len(ln.lstrip()) + 2
            continue
        if in_eff:
            ind = len(ln) - len(ln.lstrip())
            if not ln.strip() or ind < base:
                in_eff = False
                continue
            j = i                       # an action with its nested ones (“if” and “for”)
            while j + 1 < len(lines) and lines[j + 1].strip() and len(lines[j + 1]) - len(lines[j + 1].lstrip()) > ind:
                j += 1
            out.append((op, i, j, ln.strip()))
    return out


ENUM_NEXT = {"OrderStatus": ["created", "paid", "preparing", "ready", "handedToCourier", "delivered", "cancelled"],
             "PaymentKind": ["payment", "refund"], "PaymentMethod": ["card", "cash", "wallet"]}


def value_mutants(text):
    """Operator RV: replace the assigned value with another value of the same type (one or two per action)."""
    m = re.match(r"(set|link)\s+(\S+?)\.(\S+)\s*(:=|\+=)\s*(.+)$", text)
    if not m:
        return []
    kw, var, feat, op, v = m.groups()
    head = f"{kw} {var}.{feat} {op} "
    em = re.fullmatch(r"(\w+)::(\S+)", v)
    if em and em.group(1) in ENUM_NEXT:
        lits = ENUM_NEXT[em.group(1)]
        return [head + f"{em.group(1)}::{lits[(lits.index(em.group(2)) + 1) % len(lits)]}"]
    gm = re.fullmatch(r"money\((.+), (.+)\)", v)
    if gm:
        return [head + f"money({gm.group(1)}, 'EUR')", head + f"money({gm.group(1)} - 1, {gm.group(2)})"]
    table = {"now()": "inMinutes(-120)", "inMinutes(45)": "inMinutes(-45)", "e.qty": "e.qty + 1",
             "e.product.price": "money(e.product.price.total + 1, e.product.price.currency)", "address": "merchant.address",
             "paymentMethod": "PaymentMethod::wallet"}
    if v in table:
        return [head + table[v]]
    if kw == "link" and op == ":=" and v in ("merchant", "courier"):
        cls = {"merchant": "Merchant", "courier": "Courier"}[v]
        return [head + f"{cls}.allInstances()->any(x | x <> {v})"]
    return []


FRAME = [  # operator ED: an extra action outside the meaning of the operation (checks the frame conditions)
    ("payment method", ["set order.paymentMethod := PaymentMethod::wallet"]),
    ("delivery address", ["let d0 := order.delivery", "set d0.address := order.merchant.address"]),
    ("item quantity", ["let p0 := order.items->any(true)", "set p0.qty := p0.qty + 1"]),
    ("catalogue price", ["let t0 := order.items->any(true).product",
                         "set t0.price := money(t0.price.total + 10, t0.price.currency)"]),
    ("order number", ["set order.number := 'O-9999'"]),
]


def mutants(lines):
    """[(operator, operation, line, description, mutant_lines)]"""
    out = []
    acts = effect_actions(lines)
    for op, a, b, text in acts:
        out.append(("DE", op, a + 1, text, lines[:a] + lines[b + 1:]))
        ind = lines[a][:len(lines[a]) - len(lines[a].lstrip())]
        for mt in value_mutants(text):
            out.append(("RV", op, a + 1, f"{text} ⇒ {mt.split(' ', 2)[2]}", lines[:a] + [ind + mt] + lines[a + 1:]))
    ops = {}
    for op, a, b, text in acts:
        lo, hi = ops.get(op, (a, b))
        ops[op] = (min(lo, a), max(hi, b))
    for op, (lo, hi) in ops.items():
        sig = next(ln for ln in lines if ln.startswith(f"operation {op}("))
        var = "order" if "order :" in sig else "o"
        at = hi + 1 if not lines[hi].strip().startswith("result") else hi
        for name, acts_ in FRAME:
            body = ["    " + x.replace("order.", var + ".") for x in acts_]
            out.append(("ED", op, at + 1, name, lines[:at] + body + lines[at:]))
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ct, ocl = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    lines = ct.read_text(encoding="utf-8").split("\n")
    base = run(ct, ocl)
    if base:
        print("Warning: the original version has findings:", len(base))
    rows = []
    for kind, op, ln, text, mut in mutants(lines):
        with tempfile.TemporaryDirectory() as td:
            mp = Path(td) / ct.name
            mp.write_text("\n".join(mut), encoding="utf-8")
            new = run(mp, ocl) - base
        rules = sorted({r for (r, *_) in new})
        cats = sorted({("ST" if r in STATIC else r) for r in rules})
        detail = sorted({d[:110] for (_, _, _, d) in new})
        rows.append({"operator": kind, "operation": op, "line": ln, "mutation": text, "detected": cats or ["survived"],
                     "rules": rules, "findings": len(new), "example": detail[:3]})
        print(f"{kind} {op:21} {ln:4} {text[:62]:62} → {', '.join(cats) or 'SURVIVED'} ({len(new)})")
    print()
    for kind in ("DE", "RV", "ED", None):
        rs = [r for r in rows if kind is None or r["operator"] == kind]
        alive = [r for r in rs if r["detected"] == ["survived"]]
        print(f"{kind or 'Total'}: mutants {len(rs)}, detected {len(rs) - len(alive)}, survived {len(alive)} "
              f"(strength {100 * (len(rs) - len(alive)) / len(rs):.1f} %)")
    for c in ("ST", "CO5", "CO6", "CO7", "CO8", "CO10"):
        n = sum(c in r["detected"] for r in rows)
        only = sum(r["detected"] == [c] for r in rows)
        print(f"  {c}: detects {n}, it alone — {only}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(rows, ensure_ascii=False, indent=1),
                                                                 encoding="utf-8")


if __name__ == "__main__":
    main()

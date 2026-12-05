"""Section 7.1. Pre- and postconditions of the 6.2 contracts as an OCL document for type checking.

  python -I chapters/ch07/code/p71/contracts_to_ocl.py <contracts.ct> <out.ocl> [--typed]

Without --typed the expressions are carried over as they are (Money is treated as Real, assumption NC-1).
With --typed the transformations needed for the value type Money are applied (table 7.6): access to .total and
.currency, the definition totalValue instead of the derived attribute, comparison of Money by value, not by identity.
The script prints every replacement so that it can be checked by hand.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
from ssd_check import parse_contracts  # noqa: E402

TYPED = [
    (r"e\.product\.price \* e\.qty", "e.product.price.total * e.qty"),
    (r">= merchant\.minOrder", ">= merchant.minOrder.total"),
    (r"i\.price = i\.product\.price", "(i.price.total = i.product.price.total and i.price.currency = i.product.price.currency)"),
    (r"collect\(p \| p\.amount\)", "collect(p | p.amount.total)"),
    (r"p\.amount = order\.total", "p.amount.total = order.totalValue"),
    (r"\) = order\.total$", ") = order.totalValue"),
    (r"^amount = order\.total$", "amount = order.totalValue"),
]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ct, out = sys.argv[1], sys.argv[2]
    typed = "--typed" in sys.argv
    _, contracts, _ = parse_contracts(ct)
    lines = ["-- Pre- and postconditions of the system operations (contracts 6.2) as OCL 2.4" +
             (", Money is a value type (version 3)" if typed else ", Money as Real (version 2, NC-1)"),
             "package delivery", ""]
    changes = 0
    for c in contracts:
        sig = ", ".join(f"{pn} : {('Sequence(CartItem)' if 'Tuple' in pt else pt)}" for pn, pt in c.params)
        lines.append(f"context System::{c.name}({sig}) : {c.rtype or 'OclVoid'}")
        for kind, lst in (("pre", c.pre), ("post", c.post)):
            for n, _, t, _ in lst:
                if typed:
                    for pat, rep in TYPED:
                        t2 = re.sub(pat, rep, t)
                        if t2 != t:
                            print(f"  {c.name} {n}: “{pat}” → “{rep}”")
                            changes += 1
                            t = t2
                lines.append(f"{kind} {n}: {t}")
        lines.append("")
    lines.append("endpackage")
    Path(out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Operations {len(contracts)}, replacements {changes} → {out}")


if __name__ == "__main__":
    main()

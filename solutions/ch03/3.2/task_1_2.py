"""Exercises 3.2-1 (unique products in order items) and 3.2-2 (pre- and postconditions with @pre).

  python solutions/ch03/3.2/task_1_2.py
"""
import re
import sys

from oclkit import ocl, order

sys.stdout.reconfigure(encoding="utf-8")
UNIQ = "self.items->isUnique(i | i.product)"
PRE = "qty > 0 and price >= 0 and self.status = OrderStatus::created"
POST = "self.items->size() = self.items@pre->size() + 1"

rows = [("SAY", "== Exercise 1. Invariant I4_uniqueProducts"), ("INV", "I4", "Order", UNIQ)]
for name, pos in (("O-1", [(2, 150, "pizza"), (1, 89, "juice")]), ("O-5", [(1, 150, "pizza"), (2, 150, "pizza")]),
                  ("O-6", [(1, 150, "pizza")]), ("O-7", [])):
    rows += order(name, pos) + [("CHECK", "I4", name)]
print("\n".join(ocl(rows)))

# --- exercise 2, step A: what the engine itself does ---
rows = [("SAY", "== Exercise 2. A: evaluating the postcondition with @pre by the engine"),
        ("PRE", "pre", "Order", "addItem", PRE), ("POST", "post", "Order", "addItem", POST)]
rows += order("O-1", [(2, 150, "pizza")])
rows += [("OBJ", "new", "OrderItem"), ("SET", "new", "qty", 1), ("SET", "new", "price", 40),
         ("ADD", "O-1", "items", "new"), ("POSTENGINE", "post", "O-1")]
print("\n".join(ocl(rows)))


# --- step B: own code — a state snapshot and substitution of the @pre values ---
def check_operation(label, mutate):
    """pre → snapshot → operation → each "…@pre->size()" subexpression evaluated on the snapshot → check post."""
    base = order("O", [(2, 150, "pizza")])
    pre_parts = sorted(set(re.findall(r"(self[\w.]*)@pre(->size\(\))", POST)))
    rows = base + [("INV", "pre", "Order", PRE.replace("qty > 0 and price >= 0 and ", "")), ("CHECK", "pre", "O"),
                   ("SNAP", "snapshot", "O")] + mutate
    rows += [("EVAL", f"@pre{i}", "snapshot", expr + op) for i, (expr, op) in enumerate(pre_parts)]
    out = ocl(rows)
    post = POST
    for i, (expr, op) in enumerate(pre_parts):
        value = next(l.split("\t")[2] for l in out if l.startswith(f"EVAL\t@pre{i}\t"))
        post = post.replace(f"{expr}@pre{op}", value)
    out2 = ocl(base + mutate + [("INV", "post", "Order", post), ("CHECK", "post", "O")])
    ok = next(l.split("\t")[3] for l in out2 if l.startswith("CHECK\tpost"))
    pre_ok = next(l.split("\t")[3] for l in out if l.startswith("CHECK\tpre"))
    print(f"   {label:<48} pre: {pre_ok:<6} post after substitution «{post}»: {ok}")


def add(n):
    rows = []
    for i in range(n):
        rows += [("OBJ", f"n{i}", "OrderItem"), ("SET", f"n{i}", "qty", 1), ("SET", f"n{i}", "price", 40),
                 ("ADD", "O", "items", f"n{i}")]
    return rows


print("== Exercise 2. B: snapshot and substitution")
check_operation("correct implementation (adds one item)", add(1))
check_operation("defect: adds nothing", add(0))
check_operation("defect: adds twice", add(2))
check_operation("defect: increases quantity instead of adding", [("SET", "O-i1", "qty", 3)])
check_operation("defect: adds an item and spoils an existing price", add(1) + [("SET", "O-i1", "price", 0)])

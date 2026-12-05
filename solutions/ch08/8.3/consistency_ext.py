"""Exercise 8.3-6. Two new levels for consistency.py: bidirectional associations and "constraints ↔ mutants".

  python solutions/ch08/8.3/consistency_ext.py [code.py]   (default — the implementation of 8.2)

Level A (associations): an association of the model with both ends in the code must (1) be changed consistently —
it is shown statically which methods write each end, and (2) stay symmetric after every system operation on all
101 checks.
Level M (mutants): for every model constraint — is there an implementation mutant that exactly this constraint detects.
"""
import ast
import collections
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P82, P83 = ROOT / "chapters/ch08/code/p82", ROOT / "chapters/ch08/code/p83"
for p in (P82, P83, ROOT / "chapters/ch07/code/p73", ROOT / "tools"):
    sys.path.insert(0, str(p))
import checks  # noqa: E402
import consistency as base  # noqa: E402
import delivery  # noqa: E402
import extra_tests  # noqa: E402
import mutate  # noqa: E402
import run_cases  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
SOURCE = Path(sys.argv[1]) if len(sys.argv) > 1 else P82 / "delivery.py"
TEXT = SOURCE.read_text(encoding="utf-8")
INDEX = base.code_index(TEXT)


def attribute(cls, role):
    have = INDEX.get(cls, {"attrs": set()})["attrs"]
    return next((x for x in (base.snake(role), role) if x in have), None)


pairs = {}
for (cls, role), (index, _, _, target) in base.gc.MODEL.roles.items():
    pairs.setdefault(index, []).append((cls, role, target, attribute(cls, role)))
both = [ends for ends in pairs.values() if len(ends) == 2 and all(e[3] for e in ends)]
one = [ends for ends in pairs.values() if len(ends) == 2 and sum(bool(e[3]) for e in ends) == 1]


def writers(owner, name):
    """Methods that assign <something>.name or call <something>.name.append/remove; the owner is determined by the class
    of the method (self) or by the attribute name if it is unique in the code."""
    unique = sum(name in c["attrs"] for c in INDEX.values()) == 1
    out = set()
    for cls in ast.parse(TEXT).body:
        if not isinstance(cls, ast.ClassDef):
            continue
        for function in cls.body:
            if not isinstance(function, ast.FunctionDef):
                continue
            for node in ast.walk(function):
                target = None
                if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):
                    target = node
                elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                        and node.func.attr in ("append", "remove") and isinstance(node.func.value, ast.Attribute):
                    target = node.func.value
                if target is None or target.attr != name:
                    continue
                own = isinstance(target.value, ast.Name) and target.value.id == "self"
                if (own and cls.name == owner) or (not own and unique):
                    out.add(f"{cls.name}.{function.name}")
    return out


print(f"=== {SOURCE.name}")
print(f"Level A. Model associations {len(pairs)}: both ends in code — {len(both)}, only one — {len(one)}")
for ends in both:
    (c1, r1, _, a1), (c2, r2, _, a2) = ends
    w1, w2 = writers(c1, a1), writers(c2, a2)
    lonely = sorted((w1 ^ w2) - {f"{c1}.__init__", f"{c2}.__init__"})
    print(f"   {c1}.{a1} ⇔ {c2}.{a2}")
    print(f"      write the first: {', '.join(sorted(w1)) or '—'}; the second: {', '.join(sorted(w2)) or '—'}")
    if lonely:
        print(f"      a method changes only one end (check the calls): {', '.join(lonely)}")


def values(value):
    return value if isinstance(value, list) else [] if value is None else [value]


def asymmetric(system):
    """Symmetry violations over the objects reachable from the repository and the courier catalogue."""
    seen, queue = {}, list(system.repository.orders) + list(system.couriers)
    while queue:
        obj = queue.pop()
        if id(obj) in seen:
            continue
        seen[id(obj)] = obj
        for ends in both:
            for cls, _, target, name in ends:
                if type(obj).__name__ == cls:
                    queue += [v for v in values(getattr(obj, name, None)) if type(v).__name__ == target]
    broken = set()
    for obj in seen.values():
        for ends in both:
            for (cls, _, target, name), (_, _, _, back) in (ends, ends[::-1]):
                if type(obj).__name__ != cls:
                    continue
                for other in values(getattr(obj, name, None)):
                    if values(getattr(other, back, None)).count(obj) != 1:
                        broken.add(f"{cls}.{name} → {target}.{back}")
    return broken


original_after = checks.after
violations, checked = collections.Counter(), [0]


def after_symmetry(system, name, arguments, before, result):
    checked[0] += 1
    for item in asymmetric(system):
        violations[item] += 1
    return original_after(system, name, arguments, before, result)


module = mutate.load(ast.parse(TEXT))
checks.after = after_symmetry
failed = run_cases.run_all(module, checks) + extra_tests.run_extra(module, checks)
checks.after = original_after
print(f"   symmetry after every system operation: checked {checked[0]} times, violations "
      f"{sum(violations.values())} {dict(violations) or ''}; failed checks {len(failed)}")

# ---------------------------------------------------------------- рівень М
OPERATION = {"place_order": "placeOrder", "pay_order": "payOrder",
             "payment_confirmed": "paymentConfirmed", "payment_declined": "paymentDeclined",
             "cancel_unpaid": "cancelUnpaid", "accept_order": "acceptOrder",
             "accept_assignment": "acceptAssignment", "reject_assignment": "rejectAssignment",
             "mark_ready": "markReady", "pick_up_order": "pickUpOrder",
             "confirm_delivery": "confirmDelivery", "cancel_order": "cancelOrder",
             "cancel_by_operator": "cancelByOperator"}
CHECKS_TEXT = (P82 / "checks.py").read_text(encoding="utf-8")
constraints = {("pre", c.name, n) for c in base.gc.CONTRACTS for n, *_ in c.pre}
constraints |= {("post", c.name, n) for c in base.gc.CONTRACTS for n, *_ in c.post}
import re  # noqa: E402

invariants = set(re.findall(r"inv\s+([^\W\d][\wʼ]*)\s*:", base.OCL))
constraints |= {("inv", "", n) for n in invariants}
killers = collections.defaultdict(set)
refusals = [c for c in run_cases.CASES if c["kind"] == "refusal"]
CURRENT = [None]


def after_record(system, name, arguments, before, result):
    try:
        return original_after(system, name, arguments, before, result)
    except checks.ContractViolation as error:
        for item in error.names:
            if item in invariants or item == "multiplicity":
                killers[("inv", "", item)].add(CURRENT[0])
            else:
                killers[("post", OPERATION[name], item)].add(CURRENT[0])
        raise


tree = ast.parse(TEXT)
count = len(mutate.mutation_points(tree))
checks.after = after_record
for i in range(count):
    mutant, *_ = mutate.apply(tree, i)
    module = mutate.load(mutant)
    CURRENT[0] = i
    checks.POST = checks.INV = True
    for case in run_cases.CASES:
        run_cases.run_case(module, checks, case)
    for test in extra_tests.TESTS:
        try:
            test(module, checks)
        except Exception:
            pass
    checks.POST = checks.INV = False          # preconditions: a refusal test by the expectation alone
    for case in refusals:
        if not run_cases.run_case(module, checks, case):
            for name in [case["expected"]["refusal"]]:
                killers[("pre", case["call"][0], name)].add(i)
checks.after = original_after
checks.POST = checks.INV = False

print(f"Level M. Mutants {count}; model constraints {len(constraints)}")
for kind, title in (("pre", "preconditions"), ("post", "postconditions"), ("inv", "invariants")):
    group = sorted(c for c in constraints if c[0] == kind)
    alive = [c for c in group if not killers.get(c)]
    print(f"   {title}: {len(group)}, with a mutant they detect — {len(group) - len(alive)} "
          f"({100 * (len(group) - len(alive)) / len(group):.0f} %); with none — {len(alive)}")
    for _, operation, name in alive:
        in_code = name in CHECKS_TEXT if kind != "pre" else name in TEXT
        print(f"      {operation + '.' if operation else ''}{name}" + ("" if in_code else "   ← NOT in the code"))
extra_names = sorted(c[2] for c in killers if c not in constraints)
print(f"   checks outside the constraint list that fired: {extra_names or 'none'}")

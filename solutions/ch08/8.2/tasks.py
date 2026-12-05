"""Exercises 8.2-1 … 8.2-6.

  python solutions/ch08/8.2/tasks.py

The book's implementation, checks, tests and mutation analysis (chapters/ch08/code/p82) are not changed: the mutants
are created by the book's mutate.py, and new checks and tests are added here as wrappers around its modules.
Mutation score of each oracle: A — test expectations only; B — plus postconditions; C — plus invariants.
"""
import ast
import contextlib
import copy
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P82, P73 = ROOT / "chapters/ch08/code/p82", ROOT / "chapters/ch07/code/p73"
for p in (P82, P73, ROOT / "tools"):
    sys.path.insert(0, str(p))
import checks  # noqa: E402
import delivery  # noqa: E402
import extra_tests  # noqa: E402
import mutate  # noqa: E402
import run_cases  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
BOOK = {"postconditions": checks.postconditions, "invariants": checks.invariants,
        "snapshot_before": checks.snapshot_before, "run_case": run_cases.run_case, "tests": list(extra_tests.TESTS)}
TREE = ast.parse((P82 / "delivery.py").read_text(encoding="utf-8"))


@contextlib.contextmanager
def patched(**changes):
    """Temporarily replaces functions of checks; restores the book's ones on exit."""
    for name, function in changes.items():
        setattr(checks, name, function)
    try:
        yield
    finally:
        for name in changes:
            setattr(checks, name, BOOK[name])


def key(kind, cls, fn, line, desc):
    return f"[{kind}] {cls}.{fn}:{line} {desc}"


def mutants():
    for i in range(len(mutate.mutation_points(TREE))):
        tree, kind, cls, fn, line, desc = mutate.apply(TREE, i)
        yield key(kind, cls, fn, line, desc), tree


MUTANTS = list(mutants())


def killed(post, inv, cases=None, extra=()):
    """The set of mutants detected by the tests (and, if needed, by the separate complementary checks extra)."""
    out = set()
    for name, tree in MUTANTS:
        module = mutate.load(tree)
        checks.POST, checks.INV = post, inv
        found = bool(run_cases.run_all(module, checks, cases if cases is not None else run_cases.CASES))
        if not found and extra:
            extra_tests.TESTS[:] = extra
            found = bool(extra_tests.run_extra(module, checks))
            extra_tests.TESTS[:] = BOOK["tests"]
        if found:
            out.add(name)
    checks.POST = checks.INV = False
    return out


BASE = {"A": killed(False, False), "B": killed(True, False), "C": killed(True, True)}
ALL_EXTRA = killed(True, True, extra=BOOK["tests"])
n = len(MUTANTS)
print(f"Mutants {n}; the book reproduced: " + ", ".join(f"{k} {len(v)}" for k, v in BASE.items())
      + f", D {len(ALL_EXTRA)}")


def score(found):
    return f"{len(found)}/{n} = {100 * len(found) / n:.1f} %"


def without(test):
    return [t for t in BOOK["tests"] if t.__name__ != test]


# ============================================================ 1. Postcondition Q6
print("===== Exercise 1. Q6 on the planned time")


def post_q6(name, arguments, pre, r):
    out = BOOK["postconditions"](name, arguments, pre, r)
    if name == "place_order":
        created = checks.dt.datetime.fromisoformat(r.created_at)
        planned = r.delivery.planned_time if r.delivery else None
        if planned != (created + checks.dt.timedelta(minutes=45)).strftime("%Y-%m-%dT%H:%M"):
            out.append("Q6_plannedTime")
    return out


checks.dt = __import__("datetime")
target = next(name for name, _ in MUTANTS if "constant 45 → 46" in name)
print(f"   mutant: {target}")
print(f"   without Q6: oracle B detects it — {'yes' if target in BASE['B'] else 'no'}")
with patched(postconditions=post_q6):
    with_q6 = killed(True, False)
print(f"   with Q6: oracle B detects it — {'yes' if target in with_q6 else 'no'}; B: {score(BASE['B'])} → {score(with_q6)}")
print(f"   newly detected: {sorted(with_q6 - BASE['B'])}")

# ============================================================ 2. Checkout refusals
print("===== Exercise 2. Checkout refusals and boundary snapshots of R4")
import model_validate as mv  # noqa: E402
from ocl_mini import Ref  # noqa: E402

mv.OCL, mv.CT = mv.VERSIONS["v7"]
MODEL, CONTRACTS, _ = mv.load()
PLACE = next(c for c in CONTRACTS if c.name == "placeOrder")
BASKETS = {  # name: [(product, qty)]; prod4 — "Water" for 20 UAH of the same merchant
    "empty cart": [], "product of another merchant": [("prod1", 1), ("prod3", 1)],
    "zero quantity": [("prod1", 2), ("prod2", 0)],
    "sum below the minimum": [("prod2", 1)], "boundary: 1 UAH less": [("prod1", 1), ("prod4", 0.95)],
    "boundary: exactly the minimum (200)": [("prod1", 1), ("prod4", 1)], "boundary: 45 × 5 = 225": [("prod2", 5)],
    "one product at 180 (below)": [("prod1", 1)],
}
BASKETS["boundary: 199 UAH"] = [("prod5", 1)]
del BASKETS["boundary: 1 UAH less"]


def model_verdict(basket):
    """The oracle is the analysis model: the list of false checkout preconditions for such a cart."""
    snapshot = copy.deepcopy(mv.SNAP0)
    for oid, price in (("prod4", 20), ("prod5", 199)):
        snapshot["objects"][oid] = {"class": "Product", "name": oid, "price": mv.money(price)}
        snapshot["links"].append([oid, "merchant", "pr1"])
    world = mv.World(MODEL, snapshot, mv.CLOCK0, 5)
    args = {"customer": Ref("c1"), "merchant": Ref("pr1"),
            "items": [{"product": Ref(t), "qty": q} for t, q in basket],
            "address": {"city": "Kyiv", "street": "Sichovykh Striltsiv", "building": "21"}, "paymentMethod": "card"}
    failed, _, notes = mv.step(world, PLACE, args)
    assert not notes, notes
    return failed


PLACING = [{"kind": "checkout", "name": name, "cart": basket, "expected": model_verdict(basket)}
           for name, basket in BASKETS.items()]
for case in PLACING:
    print(f"   {case['name']:36} model expects: {', '.join(case['expected']) or 'success'}")


def run_case_extended(m, c_module, case):
    if case["kind"] != "checkout":
        return BOOK["run_case"](m, c_module, case)
    try:
        obj = run_cases.catalog(m)
        for oid, price in (("prod4", 20), ("prod5", 199)):
            obj[oid] = m.Product(oid, m.Money(price, "UAH"), obj["pr1"])
        system = m.System([obj["cr1"], obj["cr2"]])
        items = [(obj[t], q) for t, q in case["cart"]]
        try:
            order = system.execute(system.checkout.place_order, obj["c1"], obj["pr1"], items,
                                   m.Address(**run_cases.ADDRESS), m.PaymentMethod("card"))
        except m.OperationRefused as refusal:
            return refusal.names == case["expected"]
        return not case["expected"] and order.status.value == "created" and order in system.repository.orders
    except Exception:
        return False


run_cases.run_case = run_case_extended
assert not run_cases.run_all(delivery, checks, PLACING), "the new cases must pass on the correct implementation"
cases = run_cases.CASES + PLACING
after = killed(False, False, cases)
run_cases.run_case = BOOK["run_case"]
print(f"   oracle A: {score(BASE['A'])} → {score(after)} ({len(PLACING)} new cases)")
for name in sorted(after - BASE["A"]):
    print(f"      + {name}")

# ============================================================ 3. Gateway contract
print("===== Exercise 3. The contract of the provider gateway")


def snapshot_gateway(s, operation, arguments):
    out = BOOK["snapshot_before"](s, operation, arguments)
    out["log"] = list(s.gateway.log)
    return out


def post_gateway(name, arguments, pre, r):
    out = BOOK["postconditions"](name, arguments, pre, r)
    order = next((x for x in arguments if type(x).__name__ == "Order"), None)
    if order is None:
        return out
    system = CURRENT[-1]
    new = system.gateway.log[len(pre["log"]):]
    refunds = [p for p in order.payments[pre["payments_before"]:] if p.kind.value == "refund"]
    expected = [("refund", order.number)] if refunds else []
    if name == "pay_order":
        expected = [("payment", order.number)]
    if new != expected:
        out.append("GW_providerRequests")
    if system.gateway.log[:len(pre["log"])] != pre["log"]:
        out.append("GW_logUnchanged")
    return out


CURRENT = []


def snapshot_remember(s, operation, arguments):
    CURRENT.append(s)
    return snapshot_gateway(s, operation, arguments)


d5 = {name for name in ALL_EXTRA - BASE["C"]}
only_d5 = killed(True, True, extra=[t for t in BOOK["tests"] if t.__name__ == "d5"]) - BASE["C"]
with patched(snapshot_before=snapshot_remember, postconditions=post_gateway):
    checks.POST = checks.INV = True
    wrong = run_cases.run_all(delivery, checks)
    checks.POST = checks.INV = False
    assert not wrong, f"the correct implementation fails the gateway contract: {wrong[:2]}"
    gateway_b = killed(True, False)
    gateway_v = killed(True, True)
    without_d5 = killed(True, True, extra=without("d5"))
print(f"   B: {score(BASE['B'])} → {score(gateway_b)}; C: {score(BASE['C'])} → {score(gateway_v)}")
print(f"   mutants that d5 detects beyond C: {len(only_d5)}; of them the gateway contract detects {len(only_d5 & gateway_v)}")
for name in sorted(only_d5 - gateway_v):
    print(f"      not detected by the contract: {name}")
print(f"   oracle D without d5, with the gateway contract: {score(without_d5)} (the book's full D: {score(ALL_EXTRA)}); "
      f"lost against D: {len(ALL_EXTRA - without_d5)}")

# ============================================================ 4. Association consistency
print("===== Exercise 4. An invariant of the bidirectional association Delivery — Courier")


def invariants_link(orders, couriers):
    out = BOOK["invariants"](orders, couriers)
    deliveries = [z.delivery for z in orders if z.delivery is not None]
    forward = all(d.courier is None or d.courier.deliveries.count(d) == 1 for d in deliveries)
    backward = all(d.courier is k for k in couriers for d in k.deliveries)
    if not (forward and backward):
        out = sorted(out + ["A1_courierDeliveryConsistency"])
    return out


assert not run_cases.run_all(delivery, checks)
with patched(invariants=invariants_link):
    linked = killed(True, True)
    linked_without_d4 = killed(True, True, extra=without("d4"))
only_d4 = killed(True, True, extra=[t for t in BOOK["tests"] if t.__name__ == "d4"]) - BASE["C"]
print(f"   C: {score(BASE['C'])} → {score(linked)}; new: {sorted(linked - BASE['C']) or 'none'}")
print(f"   mutants that d4 detects beyond C: {len(only_d4)}; of them the invariant on the 94 checks: "
      f"{len(only_d4 & linked)}")
for name in sorted(only_d4):
    print(f"      {'invariant' if name in linked else 'other d' if name in linked_without_d4 else 'ONLY d4'}: {name}")

# ============================================================ 5. The "other object" operator
print("===== Exercise 5. Operator OA: another object of the same class")
SWAPPABLE = ("Courier", "Customer", "Merchant", "Product", "Order", "Delivery", "Payment", "OrderItem")


def argument_points(tree):
    points = []
    for cls, function in mutate.in_scope(tree):
        for node in ast.walk(function):
            if isinstance(node, ast.Call):
                for i, argument in enumerate(node.args):
                    if isinstance(argument, (ast.Name, ast.Attribute)):
                        points.append((cls, function.name, node, i))
    return points


def load_swapping(tree):
    """A mutant module with an object registry: __other__(x) returns another object of the same class, if any."""
    module = mutate.load(tree)
    registry, hits = [], [0]
    for name in SWAPPABLE:
        cls = module.__dict__[name]
        original = cls.__init__

        def init(self, *a, __original=original, **k):
            __original(self, *a, **k)
            registry.append(self)

        cls.__init__ = init

    def other(value):
        for candidate in reversed(registry):
            if type(candidate) is type(value) and candidate is not value:
                hits[0] += 1
                return candidate
        return value

    module.__dict__["__other__"] = other
    return module, registry, hits


def swapped(index):
    tree = copy.deepcopy(TREE)
    cls, fn, call, i = argument_points(tree)[index]
    description = f"[OA] {cls}.{fn}:{call.lineno} \"{ast.unparse(call)[:60]}\", argument {i + 1}"
    call.args[i] = ast.Call(ast.Name("__other__", ast.Load()), [call.args[i]], [])
    ast.fix_missing_locations(tree)
    return description, tree


rows = []
for index in range(len(argument_points(TREE))):
    description, tree = swapped(index)
    module, registry, hits = load_swapping(tree)
    verdict = {}
    for label, post, inv in (("A", False, False), ("C", True, True)):
        checks.POST, checks.INV = post, inv
        failed = False
        for case in run_cases.CASES:
            registry.clear()
            if not run_cases.run_case(module, checks, case):
                failed = True
                break
        verdict[label] = failed
    registry.clear()
    extra = []
    if not verdict["C"]:
        checks.POST = checks.INV = True
        for test in BOOK["tests"]:
            registry.clear()
            try:
                ok = test(module, checks)
            except Exception:
                ok = False
            if not ok:
                extra.append(test.__name__)
    rows.append((description, hits[0] > 0, verdict["A"], verdict["C"], extra))
checks.POST = checks.INV = False
active = [r for r in rows if r[1]]
print(f"   points: {len(rows)}; the swap happened at least once: {len(active)} (the other arguments are not objects or "
      "there is no other object of the same class during the tests)")
print(f"   among the triggered: A detects {sum(r[2] for r in active)}, C — {sum(r[3] for r in active)}, "
      f"with d1–d7 — {sum(r[3] or bool(r[4]) for r in active)}")
for description, _, _, v, extra in active:
    if not v:
        print(f"      survived C ({', '.join(extra) or 'and D'}): {description}")
silent = [r for r in rows if not r[1]]
print(f"   never triggered on the 94 checks: {len(silent)}")
only_one = [d for d, *_ in silent if "arguments" not in d and ("(self, merchant" in d or "items, address" in d)]
print(f"      among them calls that pass customer, merchant and address: {len(only_one)} — the tests have only one "
      "customer and one address")

# ============================================================ 6. Time of invariants
print("===== Exercise 6. Time of the 94 checks depending on the repository size")
original_system, original_execute = delivery.System.__init__, delivery.System.execute
SPENT = [0.0]


def timed_execute(self, *args):
    start = time.perf_counter()
    try:
        return original_execute(self, *args)
    finally:
        SPENT[0] += time.perf_counter() - start


def with_background(size):
    def init(self, couriers, clock=None):
        original_system(self, couriers, clock)
        uah = delivery.Money
        seller = delivery.Merchant("Background", uah(1, "UAH"))
        client = delivery.Customer("Background")
        goods = delivery.Product("Back", uah(10, "UAH"), seller)
        numbers = delivery.NumberGenerator()
        numbers.number_counter = numbers.code_counter = 100
        for _ in range(size):
            order = delivery.Order(client, seller, delivery.PaymentMethod.card, delivery.Clock(), numbers)
            order.add_item(goods, 1)
            order.assign_delivery(delivery.Address("Kyiv", "Background", "1"))
            self.repository.orders.append(order)
    return init


def measure(size, inv, repeats):
    """Total time inside System.execute (operation + checks), median."""
    delivery.System.__init__, delivery.System.execute = with_background(size), timed_execute
    checks.POST, checks.INV = True, inv
    cases = [c for c in run_cases.CASES if c["kind"] != "violation"]
    samples = []
    for _ in range(repeats):
        SPENT[0] = 0.0
        failed = run_cases.run_all(delivery, checks, cases)
        samples.append(SPENT[0])
    delivery.System.__init__, delivery.System.execute = original_system, original_execute
    operations = sum(len(c["path"]) + 1 for c in cases)
    return statistics.median(samples), operations, len(failed), len(cases)


print(f"   {'orders':>9} {'no invariants, ms':>20} {'invariants, ms':>19} {'times':>16} {'per op with inv., ms':>23}")
for size in (10, 100, 1000):
    repeats = 5 if size < 1000 else 3
    off, operations, failed_off, count = measure(size, False, repeats)
    on, _, failed_on, _ = measure(size, True, repeats)
    print(f"   {size:>9} {1000 * off:>20.2f} {1000 * on:>19.1f} {on / off:>16.0f} {1000 * on / operations:>23.3f}"
          + (f"   (failed: {failed_off}/{failed_on} of {count})" if failed_off or failed_on else ""))
checks.POST = checks.INV = False
print(f"   checks with operation calls: {count}; calls of execute: {operations}; postconditions are on in both columns")

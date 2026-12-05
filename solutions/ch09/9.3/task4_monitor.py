"""Exercise 9.3-4. Monitor rule D5: the state machine accepted an event although a contract precondition is violated.

  python solutions/ch09/9.3/task4_monitor.py

The book's twin_monitor.py runs unchanged on the same log; Run.dispatch is wrapped temporarily. The monitor knows
about an order only the payment method and the model configuration, so only the preconditions for which this is
enough are evaluated; the rest are marked as uncheckable. The reports are written into this folder.
"""
import collections
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for p in (ROOT / "chapters/ch09/code/p93", ROOT / "tools"):
    sys.path.insert(0, str(p))
import twin_monitor as tm  # noqa: E402
from hsm import Run  # noqa: E402
from ocl_mini import Evaluator, OclError, Ref  # noqa: E402
from ssd_check import parse_contracts, parse_domain  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
_, CONTRACTS, _ = parse_contracts(ROOT / "chapters/ch07/code/p73/contracts_v6.ct")
DOMAIN = parse_domain(ROOT / "chapters/ch07/code/p72/domain_v6.puml")
STATUSES = set(DOMAIN["enums"]["OrderStatus"])
BY_EVENT = collections.defaultdict(list)
for contract in CONTRACTS:
    if contract.event and not contract.event.startswith("after") and contract.name != "placeOrder":
        BY_EVENT[contract.event].append(contract)


class Partial:
    """The monitor's partial knowledge: only the status and payment method of the order."""

    def __init__(self, status, method):
        self.known = {"status": status, "paymentMethod": method}

    def nav(self, ref, name, pre):
        if name in self.known and self.known[name] is not None:
            return self.known[name]
        raise OclError(f"the monitor does not know \"{name}\"")

    def all_instances(self, cls, pre=False):
        raise OclError("the monitor does not know the set of objects")

    def is_new(self, r):
        return False

    def enum_ok(self, enum, literal):
        return literal in DOMAIN["enums"].get(enum, [])

    def fn(self, name, args):
        raise OclError(name)

    def cls_of(self, r):
        return "Order"


def evaluate(contract, status, method):
    """(violated preconditions, uncheckable preconditions)."""
    world = Partial(status, method)
    broken, unknown = [], []
    for name, ast, _, _ in contract.pre:
        try:
            if not Evaluator(world).ev(ast, {"order": Ref("o")}):
                broken.append(name)
        except (OclError, TypeError, AttributeError):
            unknown.append(name)
    return broken, unknown


violations, coverage = [], collections.Counter()
original = Run.dispatch


def dispatch(self, event, *args, **kwargs):
    if event not in BY_EVENT or (args and args[0] != "pool") or kwargs:
        return original(self, event, *args, **kwargs)
    statuses = sorted(s for s in self.active if s in STATUSES)
    status = statuses[0] if statuses else None
    position = len(self.events_log)
    outcome = original(self, event, *args, **kwargs)
    result = self.events_log[position]["result"]
    if result in ("discarded", "deferred"):
        return outcome
    verdicts = [(c, *evaluate(c, status, self.ctx["paymentMethod"])) for c in BY_EVENT[event]]
    allowed = [v for v in verdicts if not v[1]]           # at least one operation of this event without violations
    coverage["accepted events"] += 1
    coverage["preconditions evaluated"] += sum(len(c.pre) - len(u) for c, _, u in verdicts)
    coverage["preconditions uncheckable"] += sum(len(u) for _, _, u in verdicts)
    if not allowed:
        violations.append((self.now, self.order, event, status, self.ctx["paymentMethod"],
                           "; ".join(f"{c.name}: {', '.join(broken)}" for c, broken, _ in verdicts)))
    return outcome


original_init = Run.__init__
ORDER_NAMES = iter(dict.fromkeys(order for _, order, _ in tm.EVENTS))


def init(self, *args, **kwargs):
    original_init(self, *args, **kwargs)
    self.order = next(ORDER_NAMES)           # the monitor creates instances in the order of the first event of an order


Run.dispatch, Run.__init__ = dispatch, init
tm.OUT = HERE / "monitor_out"
tm.main()
Run.dispatch, Run.__init__ = original, original_init

print("\nD5 — the event is accepted by the model, but no operation of this event satisfies its preconditions:")
for when, order, event, status, method, detail in violations:
    print(f"  D5  t={when:>3}  {order} ({method})  event \"{event}\" in state \"{status}\": {detail}")
print(f"Total D5: {len(violations)}")
print("Coverage of D5: " + "; ".join(f"{k} {v}" for k, v in coverage.items()))
print("Events without operations with preconditions in the contracts (D5 does not check them): "
      + ", ".join(sorted({event for _, _, event in tm.EVENTS if event not in BY_EVENT})))

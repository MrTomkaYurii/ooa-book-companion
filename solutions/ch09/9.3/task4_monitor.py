"""Завдання 9.3-4. Правило Р5 монітора: автомат подію прийняв, а передумову контракту порушено.

  python solutions/ch09/9.3/task4_monitor.py

Книжковий twin_monitor.py виконується без змін на тому самому журналі; Run.dispatch тимчасово
обгорнуто. Монітор знає про замовлення лише спосіб оплати й конфігурацію моделі, тому обчислюються
тільки передумови, яким цього досить; решта позначаються як неперевірні. Звіти пишуться в цю теку.
"""
import collections
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for p in (ROOT / "chapters/ch09/code/p93-uk", ROOT / "tools"):
    sys.path.insert(0, str(p))
import twin_monitor as tm  # noqa: E402
from hsm_uk import Run  # noqa: E402
from ocl_mini_uk import Evaluator, OclError, Ref  # noqa: E402
from ssd_check_uk import parse_contracts, parse_domain  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
_, CONTRACTS, _ = parse_contracts(ROOT / "chapters/ch07/code/p73-uk/contracts_v6.ct")
DOMAIN = parse_domain(ROOT / "chapters/ch07/code/p72-uk/domain_v6.puml")
STATUSES = set(DOMAIN["enums"]["СтатусЗамовлення"])
BY_EVENT = collections.defaultdict(list)
for contract in CONTRACTS:
    if contract.event and not contract.event.startswith("after") and contract.name != "оформитиЗамовлення":
        BY_EVENT[contract.event].append(contract)


class Partial:
    """Часткове знання монітора: лише статус і спосіб оплати замовлення."""

    def __init__(self, status, method):
        self.known = {"статус": status, "спосібОплати": method}

    def nav(self, ref, name, pre):
        if name in self.known and self.known[name] is not None:
            return self.known[name]
        raise OclError(f"монітор не знає «{name}»")

    def all_instances(self, cls, pre=False):
        raise OclError("монітор не знає множини обʼєктів")

    def is_new(self, r):
        return False

    def enum_ok(self, enum, literal):
        return literal in DOMAIN["enums"].get(enum, [])

    def fn(self, name, args):
        raise OclError(name)

    def cls_of(self, r):
        return "Замовлення"


def evaluate(contract, status, method):
    """(порушені передумови, неперевірні передумови)."""
    world = Partial(status, method)
    broken, unknown = [], []
    for name, ast, _, _ in contract.pre:
        try:
            if not Evaluator(world).ev(ast, {"замовлення": Ref("з")}):
                broken.append(name)
        except (OclError, TypeError, AttributeError):
            unknown.append(name)
    return broken, unknown


violations, coverage = [], collections.Counter()
original = Run.dispatch


def dispatch(self, event, *args, **kwargs):
    if event not in BY_EVENT or (args and args[0] != "пул") or kwargs:
        return original(self, event, *args, **kwargs)
    statuses = sorted(s for s in self.active if s in STATUSES)
    status = statuses[0] if statuses else None
    position = len(self.events_log)
    outcome = original(self, event, *args, **kwargs)
    result = self.events_log[position]["результат"]
    if result in ("відкинуто", "відкладено"):
        return outcome
    verdicts = [(c, *evaluate(c, status, self.ctx["спосібОплати"])) for c in BY_EVENT[event]]
    allowed = [v for v in verdicts if not v[1]]           # хоч одна операція цієї події без порушень
    coverage["прийнятих подій"] += 1
    coverage["передумов обчислено"] += sum(len(c.pre) - len(u) for c, _, u in verdicts)
    coverage["передумов неперевірних"] += sum(len(u) for _, _, u in verdicts)
    if not allowed:
        violations.append((self.now, self.order, event, status, self.ctx["спосібОплати"],
                           "; ".join(f"{c.name}: {', '.join(broken)}" for c, broken, _ in verdicts)))
    return outcome


original_init = Run.__init__
ORDER_NAMES = iter(dict.fromkeys(order for _, order, _ in tm.EVENTS))


def init(self, *args, **kwargs):
    original_init(self, *args, **kwargs)
    self.order = next(ORDER_NAMES)           # монітор створює екземпляри в порядку першої події замовлення


Run.dispatch, Run.__init__ = dispatch, init
tm.OUT = HERE / "monitor_out"
tm.main()
Run.dispatch, Run.__init__ = original, original_init

print("\nР5 — подію прийнято моделлю, але жодна операція цієї події не виконує своїх передумов:")
for when, order, event, status, method, detail in violations:
    print(f"  Р5  t={when:>3}  {order} ({method})  подія «{event}» у стані «{status}»: {detail}")
print(f"Разом Р5: {len(violations)}")
print("Покриття Р5: " + "; ".join(f"{k} {v}" for k, v in coverage.items()))
print("Події без операцій із передумовами в контрактах (Р5 їх не перевіряє): "
      + ", ".join(sorted({event for _, _, event in tm.EVENTS if event not in BY_EVENT})))

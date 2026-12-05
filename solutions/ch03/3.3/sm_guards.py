"""Exercise 3.3-1. sm_exec.py with guards.

  python solutions/ch03/3.3/sm_guards.py

A guard in [brackets] is an expression over object attributes: comparisons = <> < <= > >=, logical and, or, not,
arithmetic + - *, numbers, attribute names and explicitly listed enumeration literals. An unknown name is
an error, not "false": otherwise a typo in a guard would silently disable the transition. Guards are evaluated when
the transition is selected; two enabled transitions are reported as non-determinism.
"""
import ast
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import sm_exec  # noqa: E402

ALLOWED = (ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.UnaryOp, ast.Not, ast.USub, ast.Compare, ast.Eq,
             ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.BinOp, ast.Add, ast.Sub, ast.Mult, ast.Name,
             ast.Load, ast.Constant)
LITERALS = {"cash", "card", "wallet"}


class GuardError(Exception):
    pass


def evaluate(guard, attrs):
    text = re.sub(r"<>", "!=", guard)
    text = re.sub(r"(?<![<>!=])=(?!=)", "==", text)
    tree = ast.parse(text, mode="eval")
    for node in ast.walk(tree):
        if not isinstance(node, ALLOWED):
            raise GuardError(f"«{guard}»: construct {type(node).__name__} is not allowed")
    env = {x: x for x in LITERALS}
    env.update(attrs)
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id not in env:
            raise GuardError(f"«{guard}»: unknown name «{node.id}»")
    return bool(eval(compile(tree, "<guard>", "eval"), {"__builtins__": {}}, env))


class GuardedMachine(sm_exec.Machine):
    def __init__(self, trans, behav, log, attrs):
        super().__init__(trans, behav, log)
        self.attrs, self.all = attrs, trans

    def step(self):
        event = self.pool[0][3]
        trigger = "" if event.startswith("⟨completion") else event
        candidates = [t for t in self.all if t["src"] == self.state and t["trigger"] == trigger]
        enabled = [t for t in candidates if not t["guard"] or evaluate(t["guard"], self.attrs)]
        if candidates:
            for t in candidates:
                if t["guard"]:
                    self.log(self.pool[0][0], f"guard [{t['guard']}] = {t in enabled}")
        if len(enabled) > 1:
            self.log(self.pool[0][0], f"NON-DETERMINISM: enabled transitions {len(enabled)}")
        self.trans = [t for t in self.all if t not in candidates or t in enabled]
        try:
            super().step()
        finally:
            self.trans = self.all

    def fire(self, t, tr):
        self.trans = self.all   # on entering a state timers are scheduled for all transitions
        super().fire(t, tr)


def run_once(path_or_lines, attrs, events, verbose=False):
    trans, behav = sm_exec.load(path_or_lines)
    log = []
    m = GuardedMachine(trans, behav, lambda t, s: log.append(f"   t={t:>2}  {s}"), attrs)
    m.run(events)
    final = m.timeline[-2][1] + " → [*]" if m.done else m.state
    return final, log


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    model = HERE / "order_guarded.puml"
    print("Machine with guard [total >= minOrder] on the payment transition (minimum order 200)")
    for total in (389, 200, 199.99, 120):
        final, log = run_once(model, {"total": total, "minOrder": 200}, [(5, "paymentConfirmed")])
        print(f"== total = {total}: state after payment — {final}")
        for line in log:
            if "guard" in line or "RTC" in line or "effect" in line:
                print(line)
    print("== Machine v5 (figure 5.20): guards [paymentMethod = cash] and [paymentMethod <> cash]")
    v5 = ROOT / "chapters/ch05/code/p54/order_states_v5.puml"
    for method in ("cash", "card"):
        for label, events in (("merchant accepts at once", [(3, "merchantAccepted")]), ("nobody does anything", [])):
            final, _ = run_once(v5, {"paymentMethod": method}, events)
            print(f"   {method:<8} {label:<26} → {final}")
    print("== Protection against typos")
    for bad in ("totl >= minOrder", "__import__('os')"):
        try:
            evaluate(bad, {"total": 1, "minOrder": 2})
        except GuardError as e:
            print(f"   rejected: {e}")


if __name__ == "__main__":
    main()

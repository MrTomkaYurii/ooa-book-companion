"""Завдання 3.3-1. sm_exec.py зі сторожовими умовами.

  python solutions/ch03/3.3/sm_guards.py

Умова в [дужках] — вираз над атрибутами обʼєкта: порівняння = <> < <= > >=, логічні and, or, not,
арифметика + - *, числа, назви атрибутів і літерали переліків, перелічені явно. Невідоме імʼя —
помилка, а не «false»: інакше описка в умові мовчки вимикала б перехід. Умови обчислюються в мить
вибору переходу; якщо придатні два переходи, це повідомляється як недетермінованість.
"""
import ast
import re
import sys
from pathlib import Path

ТУТ = Path(__file__).resolve().parent
КОРІНЬ = ТУТ.parents[2]
sys.path.insert(0, str(КОРІНЬ / "tools"))
import sm_exec_uk as sm_exec  # noqa: E402

ДОЗВОЛЕНО = (ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.UnaryOp, ast.Not, ast.USub, ast.Compare, ast.Eq,
             ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.BinOp, ast.Add, ast.Sub, ast.Mult, ast.Name,
             ast.Load, ast.Constant)
ЛІТЕРАЛИ = {"готівка", "картка", "гаманець"}


class ПомилкаУмови(Exception):
    pass


def обчислити(guard, attrs):
    text = re.sub(r"<>", "!=", guard)
    text = re.sub(r"(?<![<>!=])=(?!=)", "==", text)
    tree = ast.parse(text, mode="eval")
    for node in ast.walk(tree):
        if not isinstance(node, ДОЗВОЛЕНО):
            raise ПомилкаУмови(f"«{guard}»: конструкція {type(node).__name__} не дозволена")
    env = {x: x for x in ЛІТЕРАЛИ}
    env.update(attrs)
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id not in env:
            raise ПомилкаУмови(f"«{guard}»: невідоме імʼя «{node.id}»")
    return bool(eval(compile(tree, "<guard>", "eval"), {"__builtins__": {}}, env))


class GuardedMachine(sm_exec.Machine):
    def __init__(self, trans, behav, log, attrs):
        super().__init__(trans, behav, log)
        self.attrs, self.all = attrs, trans

    def step(self):
        event = self.pool[0][3]
        trigger = "" if event.startswith("⟨завершення") else event
        candidates = [t for t in self.all if t["src"] == self.state and t["trigger"] == trigger]
        enabled = [t for t in candidates if not t["guard"] or обчислити(t["guard"], self.attrs)]
        if candidates:
            for t in candidates:
                if t["guard"]:
                    self.log(self.pool[0][0], f"умова [{t['guard']}] = {t in enabled}")
        if len(enabled) > 1:
            self.log(self.pool[0][0], f"НЕДЕТЕРМІНОВАНІСТЬ: придатних переходів {len(enabled)}")
        self.trans = [t for t in self.all if t not in candidates or t in enabled]
        try:
            super().step()
        finally:
            self.trans = self.all

    def fire(self, t, tr):
        self.trans = self.all   # під час входу в стан таймери плануються за всіма переходами
        super().fire(t, tr)


def прогін(path_or_lines, attrs, events, verbose=False):
    trans, behav = sm_exec.load(path_or_lines)
    log = []
    m = GuardedMachine(trans, behav, lambda t, s: log.append(f"   t={t:>2}  {s}"), attrs)
    m.run(events)
    final = m.timeline[-2][1] + " → [*]" if m.done else m.state
    return final, log


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    model = ТУТ / "order_guarded.puml"
    print("Автомат з умовою [сума >= мінімальнаСума] на переході за платежем (мінімальна сума 200)")
    for сума in (389, 200, 199.99, 120):
        final, log = прогін(model, {"сума": сума, "мінімальнаСума": 200}, [(5, "платіжПідтверджено")])
        print(f"== сума = {сума}: стан після платежу — {final}")
        for line in log:
            if "умова" in line or "RTC" in line or "effect" in line:
                print(line)
    print("== Автомат v5 (рис. 5.20): умови [спосібОплати = готівка] і [спосібОплати <> готівка]")
    v5 = КОРІНЬ / "chapters/ch05/code/p54-uk/order_states_v5.puml"
    for спосіб in ("готівка", "картка"):
        for назва, events in (("продавець приймає одразу", [(3, "продавецьПрийняв")]), ("ніхто нічого не робить", [])):
            final, _ = прогін(v5, {"спосібОплати": спосіб}, events)
            print(f"   {спосіб:<8} {назва:<26} → {final}")
    print("== Захист від описок")
    for bad in ("суми >= мінімальнаСума", "__import__('os')"):
        try:
            обчислити(bad, {"сума": 1, "мінімальнаСума": 2})
        except ПомилкаУмови as e:
            print(f"   відхилено: {e}")


if __name__ == "__main__":
    main()

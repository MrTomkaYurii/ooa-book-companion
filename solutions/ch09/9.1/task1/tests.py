"""Тести етапу коду, записані ДО запиту до LLM. Запуск: python tests.py <модуль.py>."""
import importlib.util
import sys

sys.stdout.reconfigure(encoding="utf-8")
spec = importlib.util.spec_from_file_location("code", sys.argv[1])
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def raises(f):
    try:
        f()
    except ValueError:
        return True
    return False


def after_redeem(balance, total, points):
    return m.redeem(balance, total, points)


TESTS = [
    ("нарахування 225 грн = 11", lambda: m.accrued(225) == 11),
    ("нарахування 19 грн = 0", lambda: m.accrued(19) == 0),
    ("нарахування 20 грн = 1", lambda: m.accrued(20) == 1),
    ("ліміт 30 % від 225 = 67 (вниз)", lambda: m.max_redeem(1000, 225) == 67),
    ("ліміт обмежений балансом", lambda: m.max_redeem(10, 225) == 10),
    ("списання зменшує баланс", lambda: after_redeem(100, 200, 60) == (40, 140)),
    ("рівно 30 % дозволено", lambda: after_redeem(100, 200, 60)[1] == 140),
    ("понад 30 % заборонено", lambda: raises(lambda: m.redeem(100, 200, 61))),
    ("понад баланс заборонено", lambda: raises(lambda: m.redeem(5, 200, 6))),
    ("відʼємні заборонено", lambda: raises(lambda: m.redeem(5, 200, -1))),
    ("0 балів дозволено", lambda: m.redeem(5, 200, 0) == (5, 200)),
    ("скасування повертає списані", lambda: m.cancel(40, 60) == 100),
]
ok = 0
for name, t in TESTS:
    try:
        r = bool(t())
    except Exception as e:  # noqa: BLE001
        r = False
        name += f" ({type(e).__name__})"
    ok += r
    print("OK " if r else "FAIL", name)
print(f"{ok}/{len(TESTS)}")

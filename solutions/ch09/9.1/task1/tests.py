"""Tests of the code stage, written BEFORE the request to the LLM. Run: python tests.py <module.py>."""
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
    ("accrual 225 UAH = 11", lambda: m.accrued(225) == 11),
    ("accrual 19 UAH = 0", lambda: m.accrued(19) == 0),
    ("accrual 20 UAH = 1", lambda: m.accrued(20) == 1),
    ("limit 30 % of 225 = 67 (rounded down)", lambda: m.max_redeem(1000, 225) == 67),
    ("limit bounded by the balance", lambda: m.max_redeem(10, 225) == 10),
    ("redemption decreases the balance", lambda: after_redeem(100, 200, 60) == (40, 140)),
    ("exactly 30 % allowed", lambda: after_redeem(100, 200, 60)[1] == 140),
    ("above 30 % forbidden", lambda: raises(lambda: m.redeem(100, 200, 61))),
    ("above the balance forbidden", lambda: raises(lambda: m.redeem(5, 200, 6))),
    ("negative forbidden", lambda: raises(lambda: m.redeem(5, 200, -1))),
    ("0 points allowed", lambda: m.redeem(5, 200, 0) == (5, 200)),
    ("cancellation returns the redeemed points", lambda: m.cancel(40, 60) == 100),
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

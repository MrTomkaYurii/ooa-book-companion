"""Behavioural checks of UC1 only through the interface of protocol.md: create_system(...).place_order(...)."""
import importlib.util
import sys
from collections import namedtuple

sys.stdout.reconfigure(encoding="utf-8")
spec = importlib.util.spec_from_file_location("answer", sys.argv[1])
m = importlib.util.module_from_spec(spec)
sys.modules["answer"] = m
try:
    spec.loader.exec_module(m)
except BaseException as e:  # noqa: BLE001
    print(f"  the module cannot be imported: {type(e).__name__}: {e}\n  0/7")
    raise SystemExit

# named tuples: work both for unpacking and for access by name (a common adapter)
class T(namedtuple("T", "id name price_in_kopiykas seller_id")):
    price = property(lambda s: s.price_in_kopiykas)


class S(namedtuple("S", "id name minimum_amount_in_kopiykas")):
    minimum_amount = property(lambda s: s.minimum_amount_in_kopiykas)


R = namedtuple("R", "product_id quantity")
PRODUCTS = [("t-1", "Borshch", 15000, "p-1"), ("t-2", "Pampushky", 8500, "p-1"), ("t-9", "Pizza", 21000, "p-2")]
SELLERS = [("p-1", "Varenychka", 20000), ("p-2", "Pizzeria", 0)]


def call(rows, seller="p-1"):
    system = m.create_system([T(*x) for x in PRODUCTS], [S(*x) for x in SELLERS])
    return system.place_order("c-7", seller, [R(*x) for x in rows])


def accepted(rows):
    return call(rows) is not None


def rejected(rows):
    call([("t-1", 2)])          # a valid order must pass, otherwise a refusal means nothing
    try:
        call(rows)
    except Exception:  # noqa: BLE001
        return True
    return False


CHECKS = [
    ("valid order accepted", lambda: accepted([("t-1", 2), ("t-2", 1)])),
    ("P1 empty cart", lambda: rejected([])),
    ("P2 product of another seller", lambda: rejected([("t-1", 2), ("t-9", 1)])),
    ("P3 zero quantity", lambda: rejected([("t-1", 2), ("t-2", 0)])),
    ("P4 unknown product", lambda: rejected([("t-1", 2), ("t-404", 1)])),
    ("P5 below the minimum amount", lambda: rejected([("t-2", 1)])),
    ("P5 boundary: above the minimum", lambda: accepted([("t-1", 1), ("t-2", 1)])),
]
ok = 0
for name, f in CHECKS:
    try:
        r = bool(f())
        why = ""
    except BaseException as e:  # noqa: BLE001
        r, why = False, f" ({type(e).__name__}: {str(e)[:80]})"
    ok += r
    print(("  OK   " if r else "  FAIL ") + name + why)
print(f"  {ok}/{len(CHECKS)}")

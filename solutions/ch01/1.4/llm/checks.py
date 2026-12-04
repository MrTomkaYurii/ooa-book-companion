"""Поведінкові перевірки UC1 лише через інтерфейс із protocol.md: створити_систему(...).оформити_замовлення(...)."""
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
    print(f"  модуль не імпортується: {type(e).__name__}: {e}\n  0/7")
    raise SystemExit

# іменовані кортежі: підходять і для розпакування, і для доступу за імʼям (спільний адаптер)
class T(namedtuple("T", "ід назва ціна_в_копійках продавець_ід")):
    ціна = property(lambda s: s.ціна_в_копійках)


class S(namedtuple("S", "ід назва мінімальна_сума_в_копійках")):
    мінімальна_сума = property(lambda s: s.мінімальна_сума_в_копійках)


R = namedtuple("R", "товар_ід кількість")
ТОВАРИ = [("t-1", "Борщ", 15000, "p-1"), ("t-2", "Пампушки", 8500, "p-1"), ("t-9", "Піца", 21000, "p-2")]
ПРОДАВЦІ = [("p-1", "Вареничка", 20000), ("p-2", "Піцерія", 0)]


def call(rows, seller="p-1"):
    system = m.створити_систему([T(*x) for x in ТОВАРИ], [S(*x) for x in ПРОДАВЦІ])
    return system.оформити_замовлення("c-7", seller, [R(*x) for x in rows])


def accepted(rows):
    return call(rows) is not None


def rejected(rows):
    call([("t-1", 2)])          # допустиме замовлення має проходити, інакше «відмова» нічого не означає
    try:
        call(rows)
    except Exception:  # noqa: BLE001
        return True
    return False


CHECKS = [
    ("допустиме замовлення прийнято", lambda: accepted([("t-1", 2), ("t-2", 1)])),
    ("Р1 порожній кошик", lambda: rejected([])),
    ("Р2 товар іншого продавця", lambda: rejected([("t-1", 2), ("t-9", 1)])),
    ("Р3 нульова кількість", lambda: rejected([("t-1", 2), ("t-2", 0)])),
    ("Р4 невідомий товар", lambda: rejected([("t-1", 2), ("t-404", 1)])),
    ("Р5 менше мінімальної суми", lambda: rejected([("t-2", 1)])),
    ("Р5 межа: більше мінімальної", lambda: accepted([("t-1", 1), ("t-2", 1)])),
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

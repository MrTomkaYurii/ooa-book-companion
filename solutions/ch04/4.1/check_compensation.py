"""Завдання 4.1-6. Постумови й інваріант компенсації продавцю (СВ-07) на моделі з класом Компенсація."""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "ch03/3.2/frozen-uk"))
sys.stdout.reconfigure(encoding="utf-8")
from oclkit_uk import ocl, order  # noqa: E402

MODEL, CFG = HERE / "domain_compensation.puml", HERE / "roles_compensation.json"
print("1. Документ compensation.ocl:", ocl([("DOC", HERE / "compensation.ocl")], MODEL, CFG)[0].replace("\t", " "))
INV = ("self.компенсація->notEmpty() implies (self.компенсація.сума = self.сума "
       "and self.компенсація.продавець = self.продавець)")
POST = "self.компенсація->notEmpty()"


def compensation(order_name, amount, seller):
    return [("OBJ", order_name + "-к", "Компенсація"), ("SET", order_name + "-к", "сума", amount),
            ("SET", order_name + "-к", "продавець", seller), ("SET", order_name, "компенсація", order_name + "-к")]


rows = [("INV", "inv", "Замовлення", INV), ("INV", "post", "Замовлення", POST)]
cases = {"a": ("коректно: сума замовлення", 389, None), "b": ("лише сума позиції", 300, None),
         "c": ("компенсацію не нараховано", None, None), "d": ("чужому продавцю", 389, "інший")}
for name, (_label, amount, who) in cases.items():
    rows += order(name, [(2, 150, "піца"), (1, 89, "сік")])
    if who:
        rows += [("OBJ", name + "-інший", "Продавець")]
    if amount is not None:
        rows += compensation(name, amount, name + ("-інший" if who else "-піца"))
    rows += [("CHECK", "inv", name), ("CHECK", "post", name)]
out = [x.split("\t") for x in ocl(rows, MODEL, CFG)]
print("2. Перевірка на об'єктах (замовлення на 389)")
for name, (label, _a, _w) in cases.items():
    value = {k: next(x[3] for x in out if x[:3] == ["CHECK", k, name]) for k in ("inv", "post")}
    print(f"   {label:<28} інваріант: {value['inv']:<7} постумова «нараховано»: {value['post']}")

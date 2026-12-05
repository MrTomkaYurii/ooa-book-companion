"""tools/ssd_check.py з двома розширеннями (завдання 7.2-2 і 7.2-3). Книжковий інструмент не змінено.

Аргументи ті самі, що в ssd_check.py.
  1. Операції-запити: «context К::імʼя() : Тип body: вираз» у файлі OCL обчислюються за викликом x.імʼя().
     Обмеження: запит без параметрів; @pre на самому виклику не підтримується.
  2. Годинник у моделі: якщо у знімку є обʼєкт класу «Система», його атрибут поточнийЧас перед кожним
     ефектом дорівнює годиннику виконавця (тому, що повертає тепер()). Це робота середовища, а не операції,
     тож значення оновлюється ДО фіксації стану «@pre» і рамку не порушує.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import ssd_check_uk as ssd_check  # noqa: E402
from ocl_mini_uk import Evaluator, Ref, parse as ocl_parse  # noqa: E402

QUERIES = {}
_load, _call, _snapshot = ssd_check.load_ocl, Evaluator.call, ssd_check.World.snapshot


def load_ocl(path, model):
    text = "\n".join(re.sub(r"--.*", "", x) for x in Path(path).read_text(encoding="utf-8").splitlines())
    text = re.sub(r"\b(end)?package\b[^\n]*", "", text)
    for block in re.split(r"\bcontext\b", text)[1:]:
        m = re.match(r"\s*(\w[\wʼ]*)::(\w[\wʼ]*)\(\)\s*:\s*\S+\s+body\s*:(.*)", block, re.S)
        if m:
            QUERIES[(m.group(1), m.group(2))] = ocl_parse(m.group(3).strip())
    return _load(path, model)


def call(self, base, name, args, node):
    if isinstance(base, Ref):
        key = (self.w.cls_of(base), name)
        if key in QUERIES:
            return self.ev(QUERIES[key], {"self": base})
    return _call(self, base, name, args, node)


def snapshot(self):
    for obj in self.objs.values():
        if obj["cls"] == "Система" and "поточнийЧас" in self.m.attrs("Система"):
            obj["attrs"]["поточнийЧас"] = self.fn("тепер", [])
    return _snapshot(self)


ssd_check.load_ocl, Evaluator.call, ssd_check.World.snapshot = load_ocl, call, snapshot

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ssd_check.main()

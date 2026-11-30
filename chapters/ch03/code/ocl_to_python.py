"""Підрозділ 3.2. Ручний переклад інваріантів OCL (delivery.ocl) на Python і перевірка, що на тих самих
об'єктах результати збігаються з рушієм Eclipse OCL (ocl_output.txt, рядки A2).

Запуск з кореня проєкту:  python chapters/ch03/code/ocl_to_python.py
"""
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")


@dataclass
class Позиція:
    кількість: int
    ціна: float


@dataclass
class Продавець:
    мінімальна_сума: float


@dataclass
class Замовлення:
    номер: str
    продавець: Продавець
    позиції: list = field(default_factory=list)

    # derive: self.позиції->collect(п | п.ціна * п.кількість)->sum()
    @property
    def сума(self):
        return sum(п.ціна * п.кількість for п in self.позиції)


ІНВАРІАНТИ = {  # OCL → Python: forAll → all(), notEmpty() → bool(), collect/sum → sum(генератор)
    "І1": lambda з: len(з.позиції) > 0,                              # self.позиції->notEmpty()
    "І2": lambda з: all(п.кількість > 0 for п in з.позиції),         # ->forAll(п | п.кількість > 0)
    "І3": lambda з: all(п.ціна >= 0 for п in з.позиції),             # ->forAll(п | п.ціна >= 0)
    "В6": lambda з: з.сума >= з.продавець.мінімальна_сума,           # ->sum() >= self.продавець.мінімальнаСума
}

піца = Продавець(200.0)
замовлення = [
    Замовлення("З-1", піца, [Позиція(2, 150), Позиція(1, 89)]),
    Замовлення("З-2", піца, []),
    Замовлення("З-3", піца, [Позиція(0, 150), Позиція(2, 100)]),
    Замовлення("З-4", піца, [Позиція(1, 120)]),
]

python_rows = {}
print(f"   {"об'єкт":<6} {'/сума':<8}" + "".join(f" {k:<9}" for k in ІНВАРІАНТИ))
for з in замовлення:
    row = ["так" if f(з) else "ПОРУШЕНО" for f in ІНВАРІАНТИ.values()]
    python_rows[з.номер] = (f"{з.сума:.2f}".replace(".", ","), row)
    print(f"   {з.номер:<6} {python_rows[з.номер][0]:<8}" + "".join(f" {v:<9}" for v in row))

ocl_rows = {}
for line in Path(__file__).with_name("ocl_output.txt").read_text(encoding="utf-8").splitlines():
    m = re.match(r"^\s+(З-\d)\s+(\S+)\s+(.+)$", line)
    if m:
        ocl_rows[m.group(1)] = (m.group(2), m.group(3).split())
same = all(python_rows[k] == ocl_rows.get(k) for k in python_rows)
print(f"Збіг з результатами Eclipse OCL: {'так' if same else 'НІ'} "
      f"({len(python_rows)} об'єкти × {len(ІНВАРІАНТИ)} інваріанти + /сума)")

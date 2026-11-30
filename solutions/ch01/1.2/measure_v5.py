"""Завдання 1.2-3. Метрики й обсяг змін двох проєктів кур'єрів до і після В5; перевірка однакових результатів."""
import ast
import difflib
import subprocess
import sys
from decimal import Decimal as D

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, "solutions/ch01/1.2")
ПАРИ = [("chapters/ch01/code/p12_couriers_inheritance.py", "solutions/ch01/1.2/couriers_inheritance_v5.py"),
        ("chapters/ch01/code/p12_couriers_composition.py", "solutions/ch01/1.2/couriers_composition_v5.py")]


def класи(p):
    return {n.name for n in ast.parse(open(p, encoding="utf-8").read()).body if isinstance(n, ast.ClassDef)}


for до, після in ПАРИ:
    a = open(до, encoding="utf-8").read().splitlines()
    b = open(після, encoding="utf-8").read().splitlines()
    код = lambda l: l.strip() and not l.strip().startswith("#")
    додано = sum(1 for l in difflib.ndiff(a, b) if l.startswith("+ ") and код(l[2:]))
    вилучено = sum(1 for l in difflib.ndiff(a, b) if l.startswith("- ") and код(l[2:]))
    нові = sorted(класи(після) - класи(до))
    print(f"{після.split('/')[-1]}: нових класів {len(нові)} {нові}; рядків коду додано {додано}, змінено/вилучено {вилучено}")
    for p in (до, після):
        r = subprocess.run([sys.executable, "tools/oo_metrics.py", p], capture_output=True, text=True, encoding="utf-8")
        print("   ", r.stdout.strip().splitlines()[-1])

import couriers_composition_v5 as Б
import couriers_inheritance_v5 as А
print("Перевірка рівності результатів (відстані 3 км і 0,5 км):")
for назва, к_а, транспорт, умови in [
    ("самокат, штатний", А.ШтатнийЕлектросамокатКурʼєр("Іра"), Б.ЕЛЕКТРОСАМОКАТ, Б.Штатна()),
    ("самокат, партнерський", А.ПартнерськийЕлектросамокатКурʼєр("Іра"), Б.ЕЛЕКТРОСАМОКАТ, Б.Партнерська()),
    ("пішки, партнерський (мінімум 40)", А.ПартнерськийПішийКурʼєр("Іра"), Б.ПІШКИ, Б.Партнерська()),
    ("авто, позаштатний", А.ПозаштатнийАвтоКурʼєр("Іра"), Б.АВТОМОБІЛЬ, Б.Позаштатна())]:
    к_б = Б.Курʼєр("Іра", транспорт, умови)
    for відстань in (D("0.5"), D("3")):
        assert к_а.винагорода(відстань) == к_б.винагорода(відстань)
    print(f"  {назва}: 3 км — {к_а.винагорода(D('3'))} = {к_б.винагорода(D('3'))}; 0,5 км — {к_а.винагорода(D('0.5'))} = "
          f"{к_б.винагорода(D('0.5'))}; може взяти 9 кг: {к_а.може_взяти(D('9'))}")

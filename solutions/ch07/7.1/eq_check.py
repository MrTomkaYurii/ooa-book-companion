"""Завдання 7.1-1. Запуск OclEqCheck.java на типізованій моделі.

  python solutions/ch07/7.1/eq_check.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "solutions/common"))
sys.stdout.reconfigure(encoding="utf-8")
from javarun import run  # noqa: E402

P71 = ROOT / "chapters/ch07/code/p71-uk"
TYPES = "Адреса,Гроші,ДатаЧас,КодЗамовлення"     # класи «dataType» у domain_v5.puml
for title, jobs in (("delivery_v3.ocl + contracts_v2.ocl (вирази без перетворень)", "jobs_r2_typed_old.txt"),
                    ("delivery_v4.ocl + contracts_v3.ocl (після виправлень книги)", "jobs_r3_typed_new.txt")):
    code, out, err = run([HERE / "OclEqCheck.java"], [P71 / "domain_v5_typed.ecore", P71 / jobs, TYPES])
    if code:
        sys.exit(err)
    print(f"===== {title}")
    print(out)

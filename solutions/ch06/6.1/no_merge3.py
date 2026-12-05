"""Завдання 6.1-4. Пастка неявного зʼєднання: та сама схема без злиття з3 у семантиці UML і BPMN."""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.stdout.reconfigure(encoding="utf-8")
text = (ROOT / "chapters/ch06/code/p61-uk/order_process_v2.act").read_text(encoding="utf-8")
for old, new in (("вузол з3   злиття\n", ""), ("з1, з3, а13", "з1, а13"), ("потік з3 -> а13\n", ""),
                 ("перериває т1 -> з3", "перериває т1 -> а13"), ("перериває с1 -> з3", "перериває с1 -> а13")):
    assert text.count(old) == 1, old
    text = text.replace(old, new)
(HERE / "order_process_no_merge3.act").write_text(text, encoding="utf-8", newline="\n")
out = subprocess.run([sys.executable, str(ROOT / "tools/activity_check_uk.py"), str(HERE / "order_process_no_merge3.act"),
                      "--sm", str(ROOT / "chapters/ch05/code/p54-uk/order_states_v5.puml")], capture_output=True,
                     encoding="utf-8").stdout
print("Семантика UML (activity_check.py), модель без з3:")
for line in out.splitlines():
    if line.startswith(("[НІ", "      ", "Підсумок", "Гра")):
        print("  " + line.strip()[:160])

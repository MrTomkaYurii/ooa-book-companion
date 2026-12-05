"""Завдання 6.1-3. Три помилки табл. 6.4 у процесі версії 2 і реакція activity_check.py.

  python solutions/ch06/6.1/inject_errors.py
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.stdout.reconfigure(encoding="utf-8")
BASE = (ROOT / "chapters/ch06/code/p61-uk/order_process_v2.act").read_text(encoding="utf-8")


def sub(text, old, new, count=1):
    assert text.count(old) == count, old
    return text.replace(old, new)


def no_merge(t):          # «дві стрілки в дію — це „або“»: злиття перед «Прийняти замовлення» прибрано
    t = sub(t, "вузол з1   злиття\n", "")
    t = sub(t, ", з1, з3", ", з3")
    t = sub(t, "потік р1 -> з1 [спосібОплати = готівка]\n", "потік р1 -> а4 [спосібОплати = готівка]\n")
    t = sub(t, "потік о2 -> з1\n", "потік о2 -> а4\n")
    return sub(t, "потік з1 -> а4\n", "")


def merge_after_fork(t):  # «після розгалуження гілки можна обʼєднати ромбом»
    return sub(t, "вузол зʼ1  зʼєднання", "вузол зʼ1  злиття")


def no_else(t):           # «умови рішення можна не доводити до повноти»
    return sub(t, "потік р2 -> з2 [else]", "потік р2 -> з2 [спосібОплати = картка]")


MUT = {"Е1 неявне зʼєднання (прибрано злиття)": no_merge, "Е2 злиття замість зʼєднання": merge_after_fork,
       "Е3 неповні умови рішення": no_else}


def run(text):
    f = HERE / "_tmp.act"
    f.write_text(text, encoding="utf-8")
    out = subprocess.run([sys.executable, str(ROOT / "tools/activity_check_uk.py"), str(f), "--domain",
                          str(ROOT / "chapters/ch05/code/p54-uk/domain_v4.puml"), "--sm",
                          str(ROOT / "chapters/ch05/code/p54-uk/order_states_v5.puml")], capture_output=True,
                         encoding="utf-8").stdout
    f.unlink()
    stats = {m.group(1): int(m.group(2)) for m in re.finditer(r"\] (АД\d+): зауважень (\d+)", out)}
    total = int(re.search(r"Підсумок: зауважень (\d+)", out).group(1))
    return out, {k: v for k, v in stats.items() if v}, total


def apply_all(t, which):
    for name, f in MUT.items():
        if name in which:
            t = f(t)
    return t


for name, f in MUT.items():
    out, stats, total = run(f(BASE))
    print(f"{name:<40} зауважень {total:>2}: {stats}")
    for line in out.splitlines():
        if line.startswith("      "):
            print("   " + line.strip()[:170])
text = apply_all(BASE, set(MUT))
(HERE / "order_process_3errors.act").write_text(text, encoding="utf-8", newline="\n")
out, stats, total = run(text)
print(f"{'усі три разом':<40} зауважень {total:>2}: {stats}")
print("первинні причини: 3; зауважень понад три (вторинні або повторні):", max(total - 3, 0))

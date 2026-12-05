"""Exercise 6.1-3. Three errors of table 6.4 in process version 2 and the reaction of activity_check.py.

  python solutions/ch06/6.1/inject_errors.py
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.stdout.reconfigure(encoding="utf-8")
BASE = (ROOT / "chapters/ch06/code/p61/order_process_v2.act").read_text(encoding="utf-8")


def sub(text, old, new, count=1):
    assert text.count(old) == count, old
    return text.replace(old, new)


def no_merge(t):          # "two arrows into an action mean or": the merge before "Accept order" is removed
    t = sub(t, "node j1     merge\n", "")
    t = sub(t, ", j1, j3", ", j3")
    t = sub(t, "flow d1 -> j1 [paymentMethod = cash]\n", "flow d1 -> a4 [paymentMethod = cash]\n")
    t = sub(t, "flow o2 -> j1\n", "flow o2 -> a4\n")
    return sub(t, "flow j1 -> a4\n", "")


def merge_after_fork(t):  # "after a fork the branches may be combined by a diamond"
    return sub(t, "node jm1    join", "node jm1    merge")


def no_else(t):           # "decision guards need not be complete"
    return sub(t, "flow d2 -> j2 [else]", "flow d2 -> j2 [paymentMethod = card]")


MUT = {"E1 implicit join (merge removed)": no_merge, "E2 merge instead of join": merge_after_fork,
       "E3 incomplete decision guards": no_else}


def run(text):
    f = HERE / "_tmp.act"
    f.write_text(text, encoding="utf-8")
    out = subprocess.run([sys.executable, str(ROOT / "tools/activity_check.py"), str(f), "--domain",
                          str(ROOT / "chapters/ch05/code/p54/domain_v4.puml"), "--sm",
                          str(ROOT / "chapters/ch05/code/p54/order_states_v5.puml")], capture_output=True,
                         encoding="utf-8").stdout
    f.unlink()
    stats = {m.group(1): int(m.group(2)) for m in re.finditer(r"\] (AD\d+): findings (\d+)", out)}
    total = int(re.search(r"Summary: findings (\d+)", out).group(1))
    return out, {k: v for k, v in stats.items() if v}, total


def apply_all(t, which):
    for name, f in MUT.items():
        if name in which:
            t = f(t)
    return t


for name, f in MUT.items():
    out, stats, total = run(f(BASE))
    print(f"{name:<40} findings {total:>2}: {stats}")
    for line in out.splitlines():
        if line.startswith("      "):
            print("   " + line.strip()[:170])
text = apply_all(BASE, set(MUT))
(HERE / "order_process_3errors.act").write_text(text, encoding="utf-8", newline="\n")
out, stats, total = run(text)
print(f"{'all three together':<40} findings {total:>2}: {stats}")
print("primary causes: 3; findings beyond three (secondary or repeated):", max(total - 3, 0))

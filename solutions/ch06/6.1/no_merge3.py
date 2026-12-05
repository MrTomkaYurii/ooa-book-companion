"""Exercise 6.1-4. The implicit join trap: the same diagram without the merge j3 in UML and BPMN semantics."""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.stdout.reconfigure(encoding="utf-8")
text = (ROOT / "chapters/ch06/code/p61/order_process_v2.act").read_text(encoding="utf-8")
for old, new in (("node j3     merge\n", ""), ("j1, j3, a13", "j1, a13"), ("flow j3 -> a13\n", ""),
                 ("interrupted by t1 -> j3", "interrupted by t1 -> a13"), ("interrupted by s1 -> j3", "interrupted by s1 -> a13")):
    assert text.count(old) == 1, old
    text = text.replace(old, new)
(HERE / "order_process_no_merge3.act").write_text(text, encoding="utf-8", newline="\n")
out = subprocess.run([sys.executable, str(ROOT / "tools/activity_check.py"), str(HERE / "order_process_no_merge3.act"),
                      "--sm", str(ROOT / "chapters/ch05/code/p54/order_states_v5.puml")], capture_output=True,
                     encoding="utf-8").stdout
print("UML semantics (activity_check.py), the model without j3:")
for line in out.splitlines():
    if line.startswith(("[no", "      ", "Summary", "Token")):
        print("  " + line.strip()[:160])

"""Exercise 2.4-3. How many lines changed in the Papyrus model files (.uml, .notation, .di) between two snapshots.

  python solutions/ch02/2.4/snapshot_diff.py <folder_before> <folder_after>
"""
import difflib
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
before, after = Path(sys.argv[1]), Path(sys.argv[2])
for ext in (".uml", ".notation", ".di"):
    a = next(before.glob("*" + ext), None)
    b = next(after.glob("*" + ext), None)
    if not a or not b:
        print(f"{ext:<10} missing in one of the snapshots")
        continue
    diff = list(difflib.unified_diff(a.read_text(encoding="utf-8").splitlines(),
                                     b.read_text(encoding="utf-8").splitlines(), lineterm="", n=0))
    lines = [l for l in diff if l[:1] in "+-" and not l.startswith(("+++", "---"))]
    print(f"{ext:<10} lines changed: {len(lines)}")
    for l in lines[:12]:
        print("   ", l[:160])

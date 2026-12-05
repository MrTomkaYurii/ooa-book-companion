"""Exercise 6.1-2. Combined coverage of state machine transitions by several activities (activity_check counts each separately)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from activity_check import parse, state_pairs  # noqa: E402
from model_evolution import parse_sm  # noqa: E402

sm = parse_sm(ROOT / "chapters/ch05/code/p54/order_states_v5.puml")
trans = {(t["src"], t["dst"]) for t in sm["transitions"] if "[*]" not in (t["src"], t["dst"])}
total = set()
for path in map(Path, sys.argv[1:]):
    covered = {(a, b) for a, b, *_ in state_pairs(parse(path)) if (a, b) in trans}
    new = covered - total
    total |= covered
    print(f"{path.name:<28} covers {len(covered):>2} of {len(trans)}; new: {len(new)}")
print(f"covered in total {len(total)} of {len(trans)}; not covered: "
      + (", ".join(f"{a}→{b}" for a, b in sorted(trans - total)) or "none"))

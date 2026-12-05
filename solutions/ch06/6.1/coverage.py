"""Завдання 6.1-2. Сукупне покриття переходів автомата кількома діяльностями (activity_check рахує кожну окремо)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from activity_check_uk import parse, state_pairs  # noqa: E402
from model_evolution_uk import parse_sm  # noqa: E402

sm = parse_sm(ROOT / "chapters/ch05/code/p54-uk/order_states_v5.puml")
trans = {(t["src"], t["dst"]) for t in sm["transitions"] if "[*]" not in (t["src"], t["dst"])}
total = set()
for path in map(Path, sys.argv[1:]):
    covered = {(a, b) for a, b, *_ in state_pairs(parse(path)) if (a, b) in trans}
    new = covered - total
    total |= covered
    print(f"{path.name:<28} покриває {len(covered):>2} з {len(trans)}; нових: {len(new)}")
print(f"разом покрито {len(total)} з {len(trans)}; не покрито: "
      + (", ".join(f"{a}→{b}" for a, b in sorted(trans - total)) or "немає"))

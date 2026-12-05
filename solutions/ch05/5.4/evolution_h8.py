"""Exercise 5.4-5. model_evolution.py check + rule C8: mutually exclusive guards.

  python solutions/ch05/5.4/evolution_h8.py <machine.puml> [...]

C8: if there are several transitions from a state on the same event, every pair must have mutually exclusive guards.
Guards of the form "x = v" and "x <> v" are supported. A pair is exclusive if both concern the same x and are
(= v1, = v2) with v1 ≠ v2, or (= v, <> v). A transition without a guard next to another one is a violation. A guard of
another form is not analysed and is reported separately (this is not "all is well").
"""
import itertools
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from model_evolution import parse_sm  # noqa: E402

SIMPLE = re.compile(r"^\s*([\w.]+)\s*(=|<>)\s*(\w+)\s*$")


def exclusive(a, b):
    """True — exclusive; False — may be true together; None — the form was not analysed."""
    if not a or not b:
        return False
    x, y = SIMPLE.match(a), SIMPLE.match(b)
    if not x or not y:
        return None
    if x.group(1) != y.group(1):
        return False
    if x.group(2) == y.group(2) == "=":
        return x.group(3) != y.group(3)
    if {x.group(2), y.group(2)} == {"=", "<>"}:
        return x.group(3) == y.group(3)
    return False          # (<> v1, <> v2) are both true for a third value


def check_h8(path):
    groups = {}
    for t in parse_sm(path)["transitions"]:
        groups.setdefault((t["src"], t["event"]), []).append(t)
    problems, unknown, checked = [], [], 0
    for (src, event), ts in groups.items():
        for a, b in itertools.combinations(ts, 2):
            checked += 1
            verdict = exclusive(a["guard"], b["guard"])
            text = (f"{src} on «{event or 'completion'}»: [{a['guard'] or 'no guard'}] → {a['dst']} and "
                    f"[{b['guard'] or 'no guard'}] → {b['dst']}")
            if verdict is False:
                problems.append(text)
            elif verdict is None:
                unknown.append(text)
    return checked, problems, unknown


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    failed = 0
    for path in map(Path, sys.argv[1:]):
        checked, problems, unknown = check_h8(path)
        print(f"{path.name}: pairs of transitions on the same event {checked}; "
              f"[{'yes' if not problems else 'no '}] C8: findings {len(problems)}; not analysed {len(unknown)}")
        for p in problems:
            print("      " + p)
        for u in unknown:
            print("      [guard form not supported] " + u)
        failed += len(problems)
    sys.exit(1 if failed else 0)

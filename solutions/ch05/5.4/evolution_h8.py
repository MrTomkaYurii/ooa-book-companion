"""Завдання 5.4-5. model_evolution.py check + правило Н8: взаємовиключні сторожові умови.

  python solutions/ch05/5.4/evolution_h8.py <автомат.puml> [...]

Н8: якщо зі стану за тією самою подією є кілька переходів, кожна пара має мати взаємовиключні умови.
Підтримано умови виду «x = v» і «x <> v». Пара взаємовиключна, якщо обидві про той самий x і це
(= v1, = v2) з v1 ≠ v2 або (= v, <> v). Перехід без умови поряд з іншим — порушення. Умову іншої форми
правило не аналізує й повідомляє про це окремо (це не «усе гаразд»).
"""
import itertools
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from model_evolution_uk import parse_sm  # noqa: E402

SIMPLE = re.compile(r"^\s*([\wʼ.]+)\s*(=|<>)\s*([\wʼ]+)\s*$")


def exclusive(a, b):
    """True — взаємовиключні; False — можуть бути істинні разом; None — форму не проаналізовано."""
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
    return False          # (<> v1, <> v2) істинні разом для третього значення


def check_h8(path):
    groups = {}
    for t in parse_sm(path)["transitions"]:
        groups.setdefault((t["src"], t["event"]), []).append(t)
    problems, unknown, checked = [], [], 0
    for (src, event), ts in groups.items():
        for a, b in itertools.combinations(ts, 2):
            checked += 1
            verdict = exclusive(a["guard"], b["guard"])
            text = (f"{src} за «{event or 'завершенням'}»: [{a['guard'] or 'без умови'}] → {a['dst']} і "
                    f"[{b['guard'] or 'без умови'}] → {b['dst']}")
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
        print(f"{path.name}: пар переходів за тією самою подією {checked}; "
              f"[{'так' if not problems else 'НІ '}] Н8: зауважень {len(problems)}; не проаналізовано {len(unknown)}")
        for p in problems:
            print("      " + p)
        for u in unknown:
            print("      [форма умови не підтримується] " + u)
        failed += len(problems)
    sys.exit(1 if failed else 0)

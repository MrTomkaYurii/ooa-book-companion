"""Завдання 4.2-4. uc_check.py з перевіркою точок розширення (мутація М4).

  python solutions/ch04/4.2/uc_check_ep.py <requirements.json> <діаграма.puml>...

Нотація лістингу 4.7 розширена назвою точки в кінці мітки extend:
    UC13 ..> UC5 : <<extend>>\n[умова]\n{після скасування}
Нова перевірка ДП11: кожен extend називає принаймні одну точку розширення, і кожна названа точка
оголошена в РОЗШИРЮВАНОМУ прецеденті (а не деінде). Решту перевірок виконує tools/uc_check.py.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from uc_check_uk import parse  # noqa: E402

EXT_FULL = re.compile(r"^\s*(\S+)\s+\.\.>\s+(\S+)\s*:\s*<<extend>>(.*)$")


def check_points(files):
    model = parse(files)
    problems, total = [], 0
    for f in files:
        for line in Path(f).read_text(encoding="utf-8").splitlines():
            m = EXT_FULL.match(line)
            if not m:
                continue
            total += 1
            ext, base, label = m.groups()
            names = [x.strip() for group in re.findall(r"\{([^}]*)\}", label) for x in group.split(",")]
            who = f"«{model['cases'][ext]}» → «{model['cases'][base]}»"
            if not names:
                problems.append(f"extend {who}: не названо точку розширення")
            for n in names:
                if n not in model["eps"].get(base, []):
                    owners = [model["cases"][a] for a, eps in model["eps"].items() if n in eps]
                    problems.append(f"extend {who}: точка «{n}» не належить розширюваному прецеденту"
                                    + (f" (вона належить «{owners[0]}»)" if owners else " і ніде не оголошена"))
    return total, problems


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    base = subprocess.run([sys.executable, str(ROOT / "tools/uc_check_uk.py"), *sys.argv[1:]], capture_output=True,
                          encoding="utf-8").stdout.rstrip().splitlines()
    print("\n".join(base[:-1]))
    total, problems = check_points(sys.argv[2:])
    print(f"[{'так' if not problems else 'НІ '}] ДП11: звʼязків extend {total}, зауважень {len(problems)}")
    for p in problems:
        print("      " + p)
    n = int(re.search(r"зауважень (\d+)", base[-1]).group(1)) + len(problems)
    print(re.sub(r"зауважень \d+", f"зауважень {n}", base[-1]))

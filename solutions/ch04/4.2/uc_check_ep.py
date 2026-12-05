"""Exercise 4.2-4. uc_check.py with a check of extension points (mutation M4).

  python solutions/ch04/4.2/uc_check_ep.py <requirements.json> <diagram.puml>...

The notation of listing 4.7 is extended with the point name at the end of the extend label:
    UC13 ..> UC5 : <<extend>>\n[condition]\n{after cancellation}
The new check UR11: every extend names at least one extension point, and every named point is declared in
the EXTENDED use case (not elsewhere). The other checks are run by tools/uc_check.py.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from uc_check import parse  # noqa: E402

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
                problems.append(f"extend {who}: no extension point named")
            for n in names:
                if n not in model["eps"].get(base, []):
                    owners = [model["cases"][a] for a, eps in model["eps"].items() if n in eps]
                    problems.append(f"extend {who}: point «{n}» does not belong to the extended use case"
                                    + (f" (it belongs to «{owners[0]}»)" if owners else " and is declared nowhere"))
    return total, problems


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    base = subprocess.run([sys.executable, str(ROOT / "tools/uc_check.py"), *sys.argv[1:]], capture_output=True,
                          encoding="utf-8").stdout.rstrip().splitlines()
    print("\n".join(base[:-1]))
    total, problems = check_points(sys.argv[2:])
    print(f"[{'yes' if not problems else 'NO '}] UR11: extend relationships {total}, findings {len(problems)}")
    for p in problems:
        print("      " + p)
    n = int(re.search(r"findings (\d+)", base[-1]).group(1)) + len(problems)
    print(re.sub(r"findings \d+", f"findings {n}", base[-1]))

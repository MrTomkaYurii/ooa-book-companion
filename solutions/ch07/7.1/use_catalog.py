"""Exercise 7.1-5. The error catalogue of table 7.4 in USE.

  python solutions/ch07/7.1/use_catalog.py [USE folder]

The model is use/case.use, the catalogue expressions are chapters/ch07/code/p71/errors_catalog.txt.
USE is looked for by default in ~/ooa_isolated/use/use-7.5.0 (the official release of github.com/useocl/use).
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.stdout.reconfigure(encoding="utf-8")
HOME = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "ooa_isolated/use/use-7.5.0"
WORK = HERE / "use"

def use(spec, commands=None):
    args = ["java", "-Dfile.encoding=UTF-8", "-jar", str(HOME / "lib/use-gui.jar"), "-nogui", "-nr", f"-H={HOME}"]
    if commands is None:
        args += ["-c", str(spec)]
    else:
        args += [str(spec), str(commands)]
    r = subprocess.run(args, capture_output=True, encoding="utf-8", errors="replace", cwd=WORK, input="quit\n",
                       timeout=120)
    return r.returncode, (r.stdout + r.stderr).strip()


def main():
    spec = WORK / "case.use"
    model = spec.read_text(encoding="utf-8")
    code, out = use(spec)
    if code or "line " in out:
        sys.exit("The model does not compile:\n" + out)
    print("The model compiles in USE without errors")
    catalog = (ROOT / "chapters/ch07/code/p71/errors_catalog.txt").read_text(encoding="utf-8")
    print("== Catalogue of table 7.4: compilation in USE")
    for block in catalog.split("\n====\n"):
        title, text = block.strip().split("\n", 1)
        one = WORK / "one.use"
        one.write_text(model + "\nconstraints\n" + text + "\n", encoding="utf-8", newline="\n")
        code, out = use(one)
        messages = [x for x in out.splitlines() if re.search(r"line \d+|rror|arning|:\d+:\d+", x)]
        verdict = "ERR " if code or messages else "OK  "
        print(f"{verdict}{title.lstrip('# ')}")
        for message in messages[:3]:
            print("      " + re.sub(r"^.*?one\.use:", "", message)[:200])
        one.unlink()
    print("== Evaluation on objects (use/objects.soil)")
    script = WORK / "objects.cmd"
    script.write_text((WORK / "objects.soil").read_text(encoding="utf-8") + "\nquit\n", encoding="utf-8",
                      newline="\n")
    code, out = use(spec, script)
    queries = [x[2:] for x in (WORK / "objects.soil").read_text(encoding="utf-8").splitlines() if x.startswith("? ")]
    results = [x[3:] for x in out.splitlines() if x.startswith("->")]
    assert len(queries) == len(results), out
    for query, result in zip(queries, results):
        print(f"  {query:<45} {result}")


if __name__ == "__main__":
    main()

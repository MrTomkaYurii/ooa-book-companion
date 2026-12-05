"""Завдання 7.1-5. Каталог помилок табл. 7.4 в USE.

  python solutions/ch07/7.1/use_catalog.py [тека USE]

USE не приймає кириличних ідентифікаторів, тому модель (use/case_uk.use) і вирази каталогу
(chapters/ch07/code/p71-uk/errors_catalog.txt) автоматично транслітеруються латиницею.
USE типово шукається в ~/ooa_isolated/use/use-7.5.0 (офіційний випуск github.com/useocl/use).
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

LETTERS = dict(zip("абвгґдежзиіїйклмнопрстуфхцчшщюяєь",
                   ["a", "b", "v", "h", "g", "d", "e", "zh", "z", "y", "i", "yi", "j", "k", "l", "m", "n", "o", "p",
                    "r", "s", "t", "u", "f", "kh", "ts", "ch", "sh", "shch", "iu", "ia", "ie", ""]))


def latin(text):
    out = []
    for ch in text.replace("ʼ", ""):
        low = ch.lower()
        if low in LETTERS:
            piece = LETTERS[low]
            out.append(piece.capitalize() if ch != low else piece)
        else:
            out.append(ch)
    return "".join(out)


def check_names():
    """Транслітерація не повинна склеювати різні ідентифікатори."""
    words = set()
    for source in (WORK / "case_uk.use", ROOT / "chapters/ch07/code/p71-uk/errors_catalog.txt"):
        words |= set(re.findall(r"[А-ЯІЇЄҐа-яіїєґʼ_][А-ЯІЇЄҐа-яіїєґʼ_0-9]*", source.read_text(encoding="utf-8")))
    seen = {}
    for word in words:
        plain = word.replace("ʼ", "")
        assert seen.setdefault(latin(word), plain) == plain, (word, seen[latin(word)])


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
    check_names()
    model = latin((WORK / "case_uk.use").read_text(encoding="utf-8"))
    spec = WORK / "case.use"
    spec.write_text(model, encoding="utf-8", newline="\n")
    code, out = use(spec)
    if code or "line " in out:
        sys.exit("Модель не компілюється:\n" + out)
    print("Модель (транслітерована) компілюється в USE без помилок")
    catalog = (ROOT / "chapters/ch07/code/p71-uk/errors_catalog.txt").read_text(encoding="utf-8")
    print("== Каталог табл. 7.4: компіляція в USE")
    for block in catalog.split("\n====\n"):
        title, text = block.strip().split("\n", 1)
        one = WORK / "one.use"
        one.write_text(model + "\nconstraints\n" + latin(text) + "\n", encoding="utf-8", newline="\n")
        code, out = use(one)
        messages = [x for x in out.splitlines() if re.search(r"line \d+|rror|arning|:\d+:\d+", x)]
        verdict = "ПОМ " if code or messages else "ТАК "
        print(f"{verdict}{title.lstrip('# ')}")
        for message in messages[:3]:
            print("      " + re.sub(r"^.*?one\.use:", "", message)[:200])
        one.unlink()
    print("== Обчислення на обʼєктах (use/objects.soil)")
    script = WORK / "objects.cmd"
    script.write_text(latin((WORK / "objects.soil").read_text(encoding="utf-8")) + "\nquit\n", encoding="utf-8",
                      newline="\n")
    code, out = use(spec, script)
    queries = [x[2:] for x in (WORK / "objects.soil").read_text(encoding="utf-8").splitlines() if x.startswith("? ")]
    results = [x[3:] for x in out.splitlines() if x.startswith("->")]
    assert len(queries) == len(results), out
    for query, result in zip(queries, results):
        print(f"  {query:<45} {result}")


if __name__ == "__main__":
    main()

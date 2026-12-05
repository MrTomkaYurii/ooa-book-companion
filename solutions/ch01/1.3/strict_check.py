"""Exercise 1.3-2. Strict static check of the TypeScript and Python implementations, including variant A of exercise 1
(a new payment method without a branch in `describe`), to see whether the analyser points at the incomplete case analysis.

  python solutions/ch01/1.3/strict_check.py

Required (not part of the standard library):  npm i -D typescript   and   python -m pip install mypy
If a tool is missing, the script says so and does not count the check as passed.
"""
import importlib.util
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P13 = ROOT / "chapters/ch01/code/p13"

spec = importlib.util.spec_from_file_location("installment", HERE / "installment.py")
inst = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inst)


def tool(lang):
    if lang == "TypeScript":
        tsc = shutil.which("tsc") or (ROOT / "node_modules/.bin/tsc.cmd")
        return [str(tsc), "--strict", "--noEmit", "--target", "es2022", "--lib", "es2022,dom"] if Path(str(tsc)).exists() or shutil.which("tsc") else None
    if importlib.util.find_spec("mypy"):
        return [sys.executable, "-m", "mypy", "--strict", "--python-version", "3.12"]
    if shutil.which("pyright"):
        return ["pyright"]
    return None


def check(lang, variant):
    file, _, edits_a, edit_b = inst.EDITS[lang]
    command = tool(lang)
    if not command:
        return "NOT CHECKED: the tool is not installed"
    folder = Path(tempfile.mkdtemp(prefix="strict_"))
    text = (P13 / file).read_text(encoding="utf-8")
    if variant != "original":
        text = inst.apply(text, edits_a + ([edit_b] if variant == "B" else []))
    (folder / file).write_text(text, encoding="utf-8")
    r = subprocess.run(command + [str(folder / file)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    shutil.rmtree(folder, ignore_errors=True)
    output = (r.stdout + r.stderr).strip().replace(str(folder), "")
    return f"code {r.returncode}\n      " + "\n      ".join(output.splitlines()[:12])


if __name__ == "__main__":
    for lang in ("TypeScript", "Python"):
        for variant in ("original", "A", "B"):
            print(f"{lang:<11} {variant:<9}: {check(lang, variant)}")

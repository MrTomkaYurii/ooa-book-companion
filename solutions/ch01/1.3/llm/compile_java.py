"""Компіляція й запуск відповідей Java компілятором ECJ (як у chapters/ch01/code/p13/run_all.py)."""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "solutions/common"))
import javarun  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
ECJ = next(javarun.PLUG.glob("org.eclipse.jdt.core.compiler.batch_*.jar"))
for i in range(1, 6):
    src = HERE / "runs/qwen3-14b" / f"java_{i}.java"
    code = src.read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as d:
        pub = re.search(r"^public\s+(?:final\s+)?class\s+([\w]+)", code, re.M)
        f = Path(d) / f"{pub.group(1) if pub else 'Order'}.java"
        f.write_text(code, encoding="utf-8")
        c = subprocess.run(["java", "-Duser.language=en", "-Dstdout.encoding=UTF-8", "-Dstderr.encoding=UTF-8", "-jar", str(ECJ), "--release", "21", "-encoding", "UTF-8",
                            "-nowarn", "-d", d, str(f)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        errs = re.findall(r"ERROR in .*?line (\d+)\)\s*\n.*?\n.*?\n(.*?)\n", c.stdout + c.stderr)
        if c.returncode:
            print(f"java_{i}: не компілюється, помилок {len(errs)}: " + "; ".join(f"р.{l}: {m}" for l, m in errs[:3]))
            continue
        main = None
        for cls in re.findall(r"\b(?:class|record|interface)\s+([^\s<({]+)", code):
            if (Path(d) / f"{cls}.class").exists():
                r = subprocess.run(["java", "-Dstdout.encoding=UTF-8", "-cp", d, cls], capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=60)
                if "Main method not found" not in r.stderr and "could not find" not in r.stderr.lower():
                    main = (cls, r)
                    break
        if not main:
            print(f"java_{i}: компілюється, main не знайдено")
            continue
        out = main[1].stdout + main[1].stderr
        (HERE / "runs/qwen3-14b" / f"java_{i}.out.txt").write_text(out, encoding="utf-8", newline="\n")
        print(f"java_{i}: компілюється, код повернення {main[1].returncode}")

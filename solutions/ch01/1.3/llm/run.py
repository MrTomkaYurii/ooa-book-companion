"""Завдання 1.3-5. Прогони за протоколом protocol.md: 5 запитів на мову, запуск, перевіряльник, правка «Розстрочка»."""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "solutions/common"))
sys.path.insert(0, str(HERE.parent))
import llm  # noqa: E402
import checklist_13_uk as C  # noqa: E402

PROTO = (HERE / "protocol.md").read_text(encoding="utf-8")
TEMPLATE = PROTO.split("```text\n")[1].split("```")[0]
PUML = (HERE / "model_1_13.puml").read_text(encoding="utf-8")
out_dir = HERE / "runs" / "qwen3-14b"
out_dir.mkdir(parents=True, exist_ok=True)
for lang, label, ext in (("Java 21", "java", "java"), ("Python 3.12", "py", "py")):
    for i in range(1, 6):
        prompt = TEMPLATE.replace("<вміст model_1_13.puml>", PUML).replace("<МОВА>", lang)
        a = llm.ask(HERE, f"{label}_{i}", prompt, seed=i, temperature=0.7, num_predict=3500, num_ctx=8192,
                    system="Ти — програміст.")["content"]
        code = llm.code_block(a)
        f = out_dir / f"{label}_{i}.{ext}"
        f.write_text(code, encoding="utf-8", newline="\n")
        cmd = ["java", "-Dstdout.encoding=UTF-8", "-Dstderr.encoding=UTF-8", "-J-Duser.language=en", str(f)] if ext == "java" else [sys.executable, "-X", "utf8", str(f)]
        if ext == "java":
            cmd = ["java", "-Dstdout.encoding=UTF-8", "-Dstderr.encoding=UTF-8", "-Duser.language=en", str(f)]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
            rc, out = r.returncode, r.stdout + r.stderr
        except subprocess.TimeoutExpired:
            rc, out = -1, "timeout"
        out = out.replace(str(out_dir), "<runs>")
        (out_dir / f"{label}_{i}.out.txt").write_text(out, encoding="utf-8", newline="\n")
        res = (C.java if ext == "java" else C.python)(code)
        marks = " ".join(f"П.{k.split()[0]}{'+' if ok else '−'}" for k, (ok, _) in res.items())
        first = next((l for l in out.splitlines() if re.search(r"error|Error|помилк", l)), "")
        print(f"{label}_{i}: код повернення {rc}; {marks}; {first[:150]}")

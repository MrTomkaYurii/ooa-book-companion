"""Reruns the LLM experiments that are already prepared in English (chapters 1-6 and exercises 7.1-7.2).

  python tools/rerun_llm.py            - only shows what would be done
  python tools/rerun_llm.py --run      - removes the old cached answers and runs everything (needs Ollama, qwen3:14b)
  python tools/rerun_llm.py --run 3.2  - only the steps whose path contains "3.2"

Old answers stay in git history and on the branch with the Ukrainian edition.
NOT included yet (still Ukrainian): section 7.4 and exercises 7.4, chapters 8 and 9.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S = "solutions/"
# (script, arguments, output file, folders with cached answers to remove first); the order matters
STEPS = [
    ("ch01/1.3/llm/run.py", [], "ch01/1.3/llm/run.out.txt", ["ch01/1.3/llm/runs"]),
    ("ch01/1.3/llm/compile_java.py", [], "ch01/1.3/llm/compile_java.out.txt", []),
    ("ch01/1.4/llm/run.py", [], "ch01/1.4/llm/run.out.txt", ["ch01/1.4/llm/runs", "ch01/1.4/llm/answers"]),
    ("ch02/2.4/llm_formats.py", ["run"], None, ["ch02/2.4/runs"]),
    ("ch02/2.4/llm_formats.py", ["eval"], "ch02/2.4/llm_eval.out.txt", []),
    ("ch03/3.1/llm_profile.py", [], "ch03/3.1/llm_profile.out.txt", ["ch03/3.1/runs"]),
    ("ch03/3.2/llm_ocl.py", [], "ch03/3.2/llm_ocl.out.txt", ["ch03/3.2/runs"]),
    ("ch03/3.3/llm_sm.py", [], "ch03/3.3/llm_sm.out.txt", ["ch03/3.3/runs"]),
    ("ch03/3.4/llm_c4.py", [], "ch03/3.4/llm_c4.out.txt", ["ch03/3.4/runs"]),
    ("ch04/4.1/llm_ears.py", [], "ch04/4.1/llm_ears.out.txt", ["ch04/4.1/runs"]),
    ("ch04/4.2/llm_uc.py", [], "ch04/4.2/llm_uc.out.txt", ["ch04/4.2/runs"]),
    ("ch04/4.3/llm_ssd.py", [], "ch04/4.3/llm_ssd.out.txt", ["ch04/4.3/runs"]),
    ("ch04/4.4/llm_domain.py", [], "ch04/4.4/llm_domain.out.txt", ["ch04/4.4/runs"]),
    ("ch04/4.4/llm_sm_req.py", [], "ch04/4.4/llm_sm_req.out.txt", []),
    ("ch05/5.1/llm_glossary.py", [], "ch05/5.1/llm_glossary.out.txt", ["ch05/5.1/runs"]),
    ("ch05/5.2/llm_two_ways.py", [], "ch05/5.2/llm_two_ways.out.txt", ["ch05/5.2/runs"]),
    ("ch05/5.2/llm_two_ways_relaxed.py", [], "ch05/5.2/llm_two_ways_relaxed.out.txt", []),
    ("ch05/5.3/llm_homonyms.py", [], "ch05/5.3/llm_homonyms.out.txt", ["ch05/5.3/runs"]),
    ("ch05/5.4/llm_repair.py", [], "ch05/5.4/llm_repair.out.txt", ["ch05/5.4/runs"]),
    ("ch06/6.1/llm_activity.py", [], "ch06/6.1/llm_activity.out.txt", ["ch06/6.1/runs"]),
    ("ch06/6.2/llm_ssd.py", [], "ch06/6.2/llm_ssd.out.txt", ["ch06/6.2/runs"]),
    ("ch06/6.3/llm_hsm.py", [], "ch06/6.3/llm_hsm.out.txt", ["ch06/6.3/runs"]),
    ("ch06/6.4/llm_order.py", [], "ch06/6.4/llm_order.out.txt", ["ch06/6.4/runs"]),
    ("ch06/6.4/llm_repair.py", [], "ch06/6.4/llm_repair.out.txt", []),
    ("ch07/7.1/llm_ocl.py", [], "ch07/7.1/llm_ocl.out.txt", ["ch07/7.1/runs"]),
    ("ch07/7.2/llm_contracts.py", [], "ch07/7.2/llm_contracts.out.txt", ["ch07/7.2/runs"]),
]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    run = "--run" in sys.argv
    only = [a for a in sys.argv[1:] if a != "--run"]
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    failed = []
    for script, args, out, caches in STEPS:
        if only and not any(o in script for o in only):
            continue
        assert (ROOT / S / script).exists(), script
        print(f"== {script} {' '.join(args)}" + (f"  (removes {', '.join(caches)})" if caches else ""), flush=True)
        if not run:
            continue
        for c in caches:
            shutil.rmtree(ROOT / S / c, ignore_errors=True)
        r = subprocess.run([sys.executable, str(ROOT / S / script), *args], cwd=ROOT, env=env, capture_output=True,
                           encoding="utf-8", errors="replace")
        text = r.stdout + (r.stderr if r.returncode else "")
        # no local paths in the published outputs
        for p in (str(ROOT), ROOT.as_posix(), str(Path.home()), Path.home().as_posix()):
            text = text.replace(p, "<local>")
        if out:
            (ROOT / S / out).write_text(text, encoding="utf-8", newline="\n")
        if r.returncode:
            failed.append(script)
            print("   FAILED: " + (text.strip().splitlines() or ["?"])[-1][:200], flush=True)
    if run:
        print("Failed: " + (", ".join(failed) or "none"))


if __name__ == "__main__":
    main()

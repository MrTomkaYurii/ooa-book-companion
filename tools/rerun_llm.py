"""Reruns the LLM experiments that are prepared in English (chapters 1-9).

  python tools/rerun_llm.py            - only shows what would be done
  python tools/rerun_llm.py --run      - removes the old cached answers and runs everything (needs Ollama, qwen3:14b)
  python tools/rerun_llm.py --run 3.2  - only the steps whose path contains "3.2" ("p74", "p83", "ch09" also work)

Old answers stay in git history and on the branch with the Ukrainian edition.
Several steps use the results of earlier ones, so run a whole section at a time. Exercise 9.1-1 only generates
the raw answers: the accepted_* artefacts in solutions/ch09/9.1/task1/ have to be reviewed by hand afterwards.
Java tools need OOA_TOOLCHAINS.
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
    ("../chapters/ch07/code/p74/ocl_llm.py", ["prompts"], "../chapters/ch07/code/p74/prompts_output.txt", []),
    ("../chapters/ch07/code/p74/ocl_llm.py", ["oracle"], "../chapters/ch07/code/p74/oracle_output.txt", []),
    ("../chapters/ch07/code/p74/ocl_llm.py", ["run", "en-B", "en-S", "en-Sm", "en-M", "en-P", "en-R", "en-RA", "en-P-t0.7-s1", "en-P-t0.7-s2", "en-P-t0.7-s3"], "../chapters/ch07/code/p74/run_log.txt", ["../chapters/ch07/code/p74/runs"]),
    ("../chapters/ch07/code/p74/ocl_llm.py", ["eval"], "../chapters/ch07/code/p74/eval_output.txt", []),
    ("../chapters/ch07/code/p74/ocl_llm.py", ["depth", "en-RA"], "../chapters/ch07/code/p74/depth_output.txt", []),
    ("../chapters/ch07/code/p74/ocl_llm.py", ["guard", "en-RA"], "../chapters/ch07/code/p74/guard_output.txt", []),
    ("../chapters/ch07/code/p74/analyze.py", [], "../chapters/ch07/code/p74/analyze_output.txt", []),
    ("ch07/7.4/task2.py", [], "ch07/7.4/task2.out.txt", ["ch07/7.4/runs"]),
    ("ch07/7.4/task3.py", [], "ch07/7.4/task3.out.txt", []),
    ("ch07/7.4/task4.py", [], "ch07/7.4/task4.out.txt", []),
    ("ch07/7.4/task5.py", [], "ch07/7.4/task5.out.txt", []),
    ("ch07/7.4/task6.py", [], "ch07/7.4/task6.out.txt", []),
    ("../chapters/ch08/code/p83/llm_design.py", ["run", "A", "-t0.0", "-s1"], None, ["../chapters/ch08/code/p83/runs"]),
    ("../chapters/ch08/code/p83/llm_design.py", ["run", "A", "-t0.7", "-s2"], None, []),
    ("../chapters/ch08/code/p83/llm_design.py", ["run", "A", "-t0.7", "-s3"], None, []),
    ("../chapters/ch08/code/p83/llm_design.py", ["run", "B", "-t0.0", "-s1"], None, []),
    ("../chapters/ch08/code/p83/llm_design.py", ["run", "B", "-t0.7", "-s2"], None, []),
    ("../chapters/ch08/code/p83/llm_design.py", ["run", "B", "-t0.7", "-s3"], None, []),
    ("../chapters/ch08/code/p83/llm_design.py", ["run", "C", "-t0.0", "-s1"], None, []),
    ("../chapters/ch08/code/p83/llm_design.py", ["run", "C", "-t0.7", "-s2"], None, []),
    ("../chapters/ch08/code/p83/llm_design.py", ["run", "C", "-t0.7", "-s3"], None, []),
    ("../chapters/ch08/code/p83/llm_design.py", ["run", "D", "-t0.0", "-s1"], None, []),
    ("../chapters/ch08/code/p83/llm_design.py", ["run", "D", "-t0.7", "-s2"], None, []),
    ("../chapters/ch08/code/p83/llm_design.py", ["run", "D", "-t0.7", "-s3"], None, []),
    ("../chapters/ch08/code/p83/llm_design.py", ["eval"], "../chapters/ch08/code/p83/design_eval.txt", []),
    ("../chapters/ch08/code/p83/llm_refactor.py", ["run", "R", "-t0.0", "-s1"], None, ["../chapters/ch08/code/p83/refactor"]),
    ("../chapters/ch08/code/p83/llm_refactor.py", ["run", "R", "-t0.7", "-s2"], None, []),
    ("../chapters/ch08/code/p83/llm_refactor.py", ["run", "S", "-t0.0", "-s1"], None, []),
    ("../chapters/ch08/code/p83/llm_refactor.py", ["run", "S", "-t0.7", "-s2"], None, []),
    ("../chapters/ch08/code/p83/llm_refactor.py", ["eval"], "../chapters/ch08/code/p83/refactor_eval.txt", []),
    ("../chapters/ch08/code/p83/consistency.py", [], None, []),
    ("ch08/8.3/llm_ch8.py", [], "ch08/8.3/llm_ch8.out.txt", ["ch08/8.3/runs"]),
    ("ch08/8.3/analyze_ch8.py", [], "ch08/8.3/analyze_ch8.out.txt", []),
    ("../chapters/ch09/code/p91/pipeline_demo.py", ["run"], None, ["../chapters/ch09/code/p91/runs"]),
    ("../chapters/ch09/code/p91/pipeline_demo.py", ["eval"], None, []),
    ("ch09/9.1/task1.py", ["glossary"], None, ["ch09/9.1/task1/runs"]),
    ("ch09/9.1/task1.py", ["model"], None, []),
    ("ch09/9.1/task1.py", ["ocl"], None, []),
    ("ch09/9.1/task1.py", ["contract"], None, []),
    ("ch09/9.1/task1.py", ["duties"], None, []),
    ("ch09/9.1/task1.py", ["code"], None, []),
    ("ch09/9.1/task2.py", [], "ch09/9.1/task2.out.txt", ["ch09/9.1/runs"]),
    ("ch09/9.1/task3.py", [], "ch09/9.1/task3.out.txt", ["ch09/9.1/task3/runs"]),
    ("ch09/9.1/task5.py", [], "ch09/9.1/task5.out.txt", []),
    ("ch09/9.1/task6.py", [], "ch09/9.1/task6.out.txt", []),
    ("../chapters/ch09/code/p92/eval_study.py", ["metrics"], None, []),
    ("../chapters/ch09/code/p92/eval_study.py", ["judge", "J1", "0.0", "1"], None, ["../chapters/ch09/code/p92/judge"]),
    ("../chapters/ch09/code/p92/eval_study.py", ["judge", "J2", "0.0", "1"], None, []),
    ("../chapters/ch09/code/p92/eval_study.py", ["judge", "J1", "0.7", "2"], None, []),
    ("../chapters/ch09/code/p92/eval_study.py", ["judge_eval"], None, []),
    ("../chapters/ch09/code/p92/eval_study.py", ["spread"], None, []),
    ("ch09/9.2/task1_5.py", [], "ch09/9.2/task1_5.out.txt", []),
    ("ch09/9.2/task2.py", [], "ch09/9.2/task2.out.txt", []),
    ("ch09/9.2/task3.py", [], "ch09/9.2/task3.out.txt", ["ch09/9.2/runs"]),
    ("ch09/9.3/task5.py", [], "ch09/9.3/task5.out.txt", ["ch09/9.3/runs"]),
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
            (ROOT / S / c).mkdir(parents=True, exist_ok=True)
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

"""Section 8.3. Code refactoring by a large language model and three oracles: tests, mutations, consistency with the model.

  python -I chapters/ch08/code/p83/llm_refactor.py run <task> [-tT -sS]
  python -I chapters/ch08/code/p83/llm_refactor.py eval

Tasks:
  R - "readability": improve readability and remove duplication without changing behaviour and the public interface;
  S - "state": move the behaviour of order states into the State pattern (GRASP Polymorphism, exercise 1 of 8.1).
Oracles: (1) the 94 checks of 7.3 + 7 checks D1-D7 with postconditions and invariants (8.2);
(2) mutation score of the refactored code with oracle D (mutate.py --src);
(3) consistency model/design/specification <-> code (consistency.py).
"""
import ast
import json
import re
import subprocess
import sys
import types
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
P82 = ROOT / "chapters/ch08/code/p82"
sys.path.insert(0, str(P82))
sys.stdout.reconfigure(encoding="utf-8")
import checks  # noqa: E402
import extra_tests  # noqa: E402
import run_cases  # noqa: E402

RUNS = HERE / "refactor"
SRC = (P82 / "delivery.py").read_text(encoding="utf-8")
LLM, OLLAMA = "qwen3:14b", "http://localhost:11434/api/chat"
TASKS = {
    "R": ("Improve the readability of this Python module and remove code duplication. Behaviour, names of public classes "
          "and methods, signatures, precondition names in refuse_if(...) and the module checks must stay unchanged."),
    "S": ("Move the behaviour of the states of class Order into the State pattern: separate state classes (created, paid, "
          "preparing, ready, handedToCourier, delivered, cancelled) with transition methods, and Order delegates to them. "
          "The public methods of Order, the attribute status (values of Status), behaviour, precondition names in "
          "refuse_if(...), the other classes and the module checks must stay unchanged."),
}


def ollama(msgs, temp, seed):
    body = json.dumps({"model": LLM, "think": False, "stream": False, "messages": msgs,
                       "options": {"temperature": temp, "seed": seed, "num_predict": 7000, "num_ctx": 13000}}).encode()
    for _ in range(5):
        try:
            req = urllib.request.Request(OLLAMA, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=3600) as r:
                d = json.loads(r.read())
            return d["message"]["content"], d.get("prompt_eval_count"), d.get("eval_count"), d.get("total_duration", 0) / 1e9
        except OSError:
            import time
            time.sleep(30)
    raise SystemExit("Ollama is not available")


def extract(text):
    blocks = re.findall(r"```(?:python)?\s*\n(.*?)```", text, re.S)
    if blocks:
        return max(blocks, key=len)
    return text


def load(src):
    mod = types.ModuleType("delivery")
    exec(compile(src, "delivery_refactored.py", "exec"), mod.__dict__)
    return mod


def cmd_run(task, temp, seed):
    RUNS.mkdir(exist_ok=True)
    name = f"{task}-t{temp}-s{seed}"
    if (RUNS / f"{name}.py").exists():
        print("cached:", name)
        return
    msgs = [{"role": "system", "content": "You are an experienced Python developer. Answer with the full text of the module in one "
                                          "```python``` block, without explanations."},
            {"role": "user", "content": f"{TASKS[task]}\n\n```python\n{SRC}```"}]
    text, pt, ot, sec = ollama(msgs, temp, seed)
    (RUNS / f"{name}.py").write_text(extract(text), encoding="utf-8")
    (RUNS / f"{name}.json").write_text(json.dumps({"task": task, "temp": temp, "seed": seed, "prompt_tokens": pt,
                                                    "out_tokens": ot, "sec": sec, "raw": text}, ensure_ascii=False),
                                       encoding="utf-8")
    print(f"{name}: {sec:.0f} s, output {ot} tokens")


def evaluate(path):
    src = path.read_text(encoding="utf-8")
    row = {"run": path.stem, "lines": src.count("\n")}
    try:
        ast.parse(src)
        m = load(src)
    except Exception as e:
        row.update({"compiles": False, "error": f"{type(e).__name__}: {e}"[:150]})
        return row
    row["compiles"] = True
    checks.POST = checks.INV = True
    failed = run_cases.run_all(m, checks)
    extra = extra_tests.run_extra(m, checks)
    checks.POST = checks.INV = False
    row["7.3 tests failed"] = len(failed)
    row["kinds of failed"] = sorted({c["kind"] for c in failed})
    row["D1-D7 failed"] = extra
    if not failed and not extra:
        subprocess.run([sys.executable, "-I", str(P82 / "mutate.py"), "--src", str(path), "--json",
                            str(path.with_suffix(".mut.json"))], capture_output=True, text=True, encoding="utf-8")
        rows = json.loads(path.with_suffix(".mut.json").read_text(encoding="utf-8"))
        row["mutants"] = len(rows)
        row["score D, %"] = round(100 * sum(x["D"] for x in rows) / len(rows), 1)
        row["score A, %"] = round(100 * sum(x["A"] for x in rows) / len(rows), 1)
    r = subprocess.run([sys.executable, "-I", str(HERE / "consistency.py"), str(path)], capture_output=True, text=True,
                       encoding="utf-8")
    row["consistency"] = re.findall(r"(M↔C|D↔C|S↔C)[^:]*: found (\d+), missing (\d+)", r.stdout)
    row["classes"] = len([n for n in ast.parse(src).body if isinstance(n, ast.ClassDef)])
    return row


def merge(fragment):
    """Merge of an incomplete answer with the original module (as a developer would do): classes and functions with the
    same names are replaced, new ones are inserted before class Order; the rest of the original is kept."""
    orig = ast.parse(SRC)
    try:
        frag = ast.parse(fragment)
    except SyntaxError:
        return None
    new = {n.name: n for n in frag.body if isinstance(n, (ast.ClassDef, ast.FunctionDef))}
    body, inserted = [], False
    for n in orig.body:
        name = getattr(n, "name", None)
        if isinstance(n, ast.ClassDef) and name == "Order" and not inserted:
            body += [x for k, x in new.items() if k not in {getattr(m, "name", None) for m in orig.body}]
            inserted = True
        body.append(new.get(name, n) if name in new else n)
    orig.body = body
    return ast.unparse(orig)


def cmd_eval():
    rows = [evaluate(P82 / "delivery.py")]
    rows[0]["run"] = "original (8.2)"
    for p in sorted(RUNS.glob("*.py")):
        if p.stem.endswith("_merged"):
            continue
        row = evaluate(p)
        rows.append(row)
        src = p.read_text(encoding="utf-8")
        if "class System" not in src:                  # incomplete answer - merge with the original
            m = merge(src)
            if m:
                q = p.with_name(p.stem + "_merged.py")
                q.write_text(m, encoding="utf-8")
                rows.append(evaluate(q))
    for r in rows:
        print(json.dumps(r, ensure_ascii=False))
    (HERE / "refactor_eval.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    if sys.argv[1] == "run":
        temp = float(next((a[2:] for a in sys.argv if a.startswith("-t")), 0))
        seed = int(next((a[2:] for a in sys.argv if a.startswith("-s")), 1))
        cmd_run(sys.argv[2], temp, seed)
    elif sys.argv[1] == "eval":
        cmd_eval()


if __name__ == "__main__":
    main()

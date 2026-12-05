"""Experiments with a local LLM: exercises 8.1-5, 8.3-2, 8.3-3, 8.3-4.

  python solutions/ch08/8.3/llm_ch8.py      (answers are cached in runs/; without Ollama - evaluation only)

Prompts, the .grasp format and answer extraction come from llm_design.py of section 8.3; its folder runs/ is only
read. Seeds and temperatures are those of 8.3: (0; 1), (0.7; 2), (0.7; 3).
"""
import collections
import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P81, P82, P83 = (ROOT / f"chapters/ch08/code/{x}" for x in ("p81", "p82", "p83"))
for p in (P81, P82, P83, ROOT / "tools"):
    sys.path.insert(0, str(p))
import checks  # noqa: E402
import consistency  # noqa: E402
import extra_tests  # noqa: E402
import llm_design as book  # noqa: E402
import llm_refactor  # noqa: E402
import run_cases  # noqa: E402

gc = book.gc
sys.stdout.reconfigure(encoding="utf-8")
RUNS = HERE / "runs"
SEEDS = ((0.0, 1), (0.7, 2), (0.7, 3))
THREE = ("placeOrder", "cancelByOperator", "confirmDelivery")
V2 = (P81 / "design_v2_grasp.grasp").read_text(encoding="utf-8")


def chat(name, messages, temperature, seed, num_predict=4000, num_ctx=12288):
    path = RUNS / f"{name}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    body = json.dumps({"model": book.LLM, "think": False, "stream": False, "messages": messages,
                       "options": {"temperature": temperature, "seed": seed, "num_predict": num_predict,
                                   "num_ctx": num_ctx}}).encode()
    start = time.time()
    request = urllib.request.Request(book.OLLAMA, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=3600) as response:
        answer = json.load(response)
    record = {"model": book.LLM, "options": {"temperature": temperature, "seed": seed}, "messages": messages,
              "content": answer["message"]["content"], "done_reason": answer.get("done_reason"),
              "eval_count": answer.get("eval_count"), "seconds": round(time.time() - start, 1)}
    RUNS.mkdir(exist_ok=True)
    path.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(f"[llm] {name}: {record['eval_count']} tokens, {record['seconds']} s", flush=True)
    return record


def measure(text, name, only=None, skip=()):
    """grasp_check and the metrics of cmd_eval of 8.3; only / skip restrict the list of operations."""
    path = RUNS / f"{name}.grasp"
    RUNS.mkdir(exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    design = gc.Design(path, lenient=True)
    wanted = [o for o in book.OPS if (only is None or o in only) and o not in skip]
    for op in list(design.ops):
        if op not in wanted:
            del design.ops[op]
    full = gc.CONTRACTS
    gc.CONTRACTS = [c for c in full if c.name in wanted]
    findings, metrics, _, _ = gc.check(design)
    needed = sum(len(gc.duties(c)) for c in gc.CONTRACTS)
    gc.CONTRACTS = full
    messages = [s for steps in design.ops.values() for s in steps if s["from"] != "System"]
    setters = sum(bool(re.match(r"(set|link|unlink)", s["msg"])) for s in messages)
    by = collections.Counter(f[0] for f in findings)
    return {"operations": len(design.ops), "of": len(wanted), "unrecognised": len(design.bad), "findings": findings,
            "by": by, "responsibilities": f"{metrics['responsibilities']}/{needed}", "controllers": metrics["controllers"],
            "controller share": metrics["share of controller responsibilities, %"],
            "setters": round(100 * setters / len(messages), 1) if messages else 0.0}


def line(result):
    rules = " ".join(f"{r} {result['by'].get(r, 0)}" for r in ("K1", "R1", "C1", "E1", "V1"))
    return (f"op {result['operations']}/{result['of']}, unrec {result['unrecognised']} | {rules} | total "
            f"{sum(result['by'].values())} | responsibilities {result['responsibilities']}, controllers {result['controllers']} "
            f"(their share {result['controller share']} %), setters {result['setters']} %")


def operation_text(design_text, op):
    start = design_text.index(f"operation {op}\n")
    end = design_text.find("\noperation ", start + 1)
    return design_text[start:len(design_text) if end < 0 else end].rstrip()


# ------------------------------------------------------------------ 8.1-5
def task_8_1_5():
    print("===== 8.1-5. Design of three operations by an LLM (condition \"contracts\", no GRASP rules)")
    system, user = book.build("B")
    user = user.replace("-- Write the interactions for all 13 operations.",
                        "-- Write the interactions for three operations only: " + ", ".join(THREE) + ".")
    for temperature, seed in SEEDS:
        name = f"design3-t{temperature}-s{seed}"
        record = chat(name, [{"role": "system", "content": system}, {"role": "user", "content": user}],
                      temperature, seed, num_predict=2500)
        result = measure(book.extract(record["content"]), name, only=THREE)
        print(f"   t={temperature}, s={seed}: {line(result)}")
        for rule, op, _, message in result["findings"][:6]:
            print(f"      [{rule}] {op}: {message[:150]}")


# ------------------------------------------------------------------ 8.3-2
def task_8_3_2():
    print("===== 8.3-2. A sample of three operations from v2 instead of the GRASP rules")
    system, user = book.build("B")
    classes = [x for x in V2.splitlines() if x.startswith("class ")]
    sample = "\n".join(classes) + "\n\n" + "\n\n".join(operation_text(V2, op) for op in THREE)
    user = user.replace("-- " + book.EXAMPLE, "-- Sample assignment for three operations:\n" + sample)
    assert sample in user
    rest = tuple(o for o in book.OPS if o not in THREE)
    for temperature, seed in SEEDS:
        name = f"sample-t{temperature}-s{seed}"
        record = chat(name, [{"role": "system", "content": system}, {"role": "user", "content": user}],
                      temperature, seed)
        text = book.extract(record["content"])
        print(f"   t={temperature}, s={seed} ({record['done_reason']}), all 13:  {line(measure(text, name))}")
        print(f"      only the 10 operations WITHOUT a sample: {line(measure(text, name + '.rest', only=rest))}")
    print("   for comparison - the runs of condition C of 8.3 on the same 10 operations:")
    for temperature, seed in SEEDS:
        path = P83 / "runs" / f"C-t{temperature}-s{seed}.json"
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            text = book.extract(data["messages"][-1]["content"])
            print(f"      C t={temperature}, s={seed}: {line(measure(text, f'bookC-t{temperature}-s{seed}', only=rest))}")


# ------------------------------------------------------------------ 8.3-3
ADVICE = {
    "K1": "The controller changes domain objects itself. Cause: actions were given to the controller instead of delegation. "
          "Action: the controller sends ONE domain message to the aggregate root (for example \"cancel()\"), and the state "
          "is changed by the object that owns the data.",
    "E1": "A responsibility is performed not by the owner of the data. Cause: a setter message was sent to the wrong object. "
          "Action: move the responsibility \"set X.a\" or \"link X.r\" into a message that X itself receives.",
    "C1": "An object is created by one that neither contains nor records it. Action: send \"create\" from the class that "
          "contains or records the new object (for items, payments and delivery this is Order).",
    "V1": "The sender does not see the receiver. Cause: the message bypasses the aggregate. Action: send it through "
          "Order, which has the association, or pass the object as a parameter.",
    "R1": "A responsibility of the contract effect is assigned to nobody. Action: add a message that performs it.",
}


def diagnosis(findings, design):
    groups = collections.defaultdict(list)
    for rule, op, _, message in findings:
        groups[rule].append(f"{op}: {message}")
    lines = ["Diagnosis of the causes of violations in your description of interactions:"]
    for rule, items in sorted(groups.items(), key=lambda x: -len(x[1])):
        lines.append(f"\n[{rule}, cases {len(items)}] {ADVICE.get(rule, '')}\nExamples: " + "; ".join(items[:3]))
    if any(re.match(r"(set|link|unlink)", s["msg"]) for st in design.ops.values() for s in st):
        lines.append("\nCommon cause: messages are named as setters (\"set...\"). Name messages by the intention in the "
                     "domain; leave responsibilities in square brackets.")
    lines.append("\nRedesign, removing the CAUSES. Answer with the full description of all 13 operations between <GRASP> and </GRASP>.")
    return "\n".join(lines)


def task_8_3_3():
    print("===== 8.3-3. Repair by diagnosis instead of the list of violations (condition D)")
    for path in sorted((P83 / "runs").glob("D-*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        temperature, seed = data["temp"], data["seed"]
        first = data["messages"][:3]                      # system, request, first answer of the run of 8.3
        before_text = book.extract(first[2]["content"])
        name = f"diag-t{temperature}-s{seed}"
        before = measure(before_text, name + ".before")
        full = gc.Design(RUNS / f"{name}.before.grasp", lenient=True)
        record = chat(name, first + [{"role": "user", "content": diagnosis(before["findings"], full)}],
                      temperature, seed)
        print(f"   t={temperature}, s={seed}: first answer (common):  {line(before)}")
        print(f"      after DIAGNOSIS ({record['done_reason']}):      "
              f"{line(measure(book.extract(record['content']), name))}")
        if len(data["messages"]) >= 5:
            listed = book.extract(data["messages"][-1]["content"])
            print(f"      section 8.3: after the LIST of violations:  {line(measure(listed, name + '.list'))}")


# ------------------------------------------------------------------ 8.3-4
def apply_patch(source, patch_text):
    folder = Path(tempfile.mkdtemp())
    (folder / "delivery.py").write_text(source, encoding="utf-8", newline="\n")
    body = re.sub(r"(?m)^--- .*$", "--- a/delivery.py", patch_text)
    body = re.sub(r"(?m)^\+\+\+ .*$", "+++ b/delivery.py", body)
    if "--- a/delivery.py" not in body:
        body = "--- a/delivery.py\n+++ b/delivery.py\n" + body
    (folder / "p.diff").write_text(body.rstrip("\n") + "\n", encoding="utf-8", newline="\n")
    r = subprocess.run(["git", "apply", "--recount", "--ignore-whitespace", "p.diff"], cwd=folder, capture_output=True,
                       encoding="utf-8")
    return ((folder / "delivery.py").read_text(encoding="utf-8"), "") if r.returncode == 0 else (None, r.stderr.strip())


def task_8_3_4():
    print("===== 8.3-4. The \"State\" refactoring as a patch")
    task = (llm_refactor.TASKS["S"] + " Answer with ONLY a patch in unified diff format for the file delivery.py "
            "in one ```diff``` block: lines --- and +++, @@ hunks, unchanged context lines verbatim. "
            "Do not repeat the whole module.")
    messages = [{"role": "system", "content": "You are an experienced Python developer."},
                {"role": "user", "content": f"{task}\n\n```python\n{llm_refactor.SRC}```"}]
    for temperature, seed in SEEDS[:2]:
        name = f"patch-t{temperature}-s{seed}"
        record = chat(name, messages, temperature, seed, num_predict=6000, num_ctx=16384)
        blocks = re.findall(r"```(?:diff|patch)?\s*\n(.*?)```", record["content"], re.S)
        patch = max(blocks, key=len) if blocks else record["content"]
        (RUNS / f"{name}.diff").write_text(patch, encoding="utf-8", newline="\n")
        hunks = len(re.findall(r"(?m)^@@", patch))
        added = len(re.findall(r"(?m)^\+(?!\+\+)", patch))
        removed = len(re.findall(r"(?m)^-(?!--)", patch))
        print(f"   t={temperature}, s={seed} ({record['eval_count']} tokens, {record['done_reason']}): "
              f"@@ hunks {hunks}, added {added}, removed {removed}")
        result, error = apply_patch(llm_refactor.SRC, patch)
        if result is None:
            print(f"      the patch DOES NOT APPLY: {error.splitlines()[0][:200] if error else '?'}")
            continue
        (RUNS / f"{name}.py").write_text(result, encoding="utf-8", newline="\n")
        try:
            module = llm_refactor.load(result)
        except Exception as e:
            print(f"      applied, but the module does not load: {type(e).__name__}: {e}")
            continue
        checks.POST = checks.INV = True
        failed = run_cases.run_all(module, checks)
        extra = extra_tests.run_extra(module, checks)
        checks.POST = checks.INV = False
        print(f"      tests: failed {len(failed)} of 94, {len(extra)} of 7 {extra}")
        consistency.report(RUNS / f"{name}.py")


if __name__ == "__main__":
    chosen = sys.argv[1:] or ["8.1-5", "8.3-2", "8.3-3", "8.3-4"]
    for key, function in (("8.1-5", task_8_1_5), ("8.3-2", task_8_3_2), ("8.3-3", task_8_3_3),
                          ("8.3-4", task_8_3_4)):
        if key in chosen:
            function()

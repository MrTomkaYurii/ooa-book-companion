"""Exercise 9.1-2. Experiment 8.3, condition C, with a sample assignment of three operations instead of the GRASP rules (condition Sa).

The sample is taken from design v2 (design_v2_grasp.grasp). Runs as in 8.3: t=0 seed 1; t=0.7 seeds 2 and 3.
"""
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "chapters/ch08/code/p83"))
import llm_design as D  # noqa: E402

HERE = Path(__file__).resolve().parent
D.RUNS = HERE / "runs"
D.RUNS.mkdir(exist_ok=True)
SAMPLE_OPS = ("placeOrder", "paymentConfirmed", "acceptAssignment")


def sample():
    text = (ROOT / "chapters/ch08/code/p81/design_v2_grasp.grasp").read_text(encoding="utf-8")
    classes = [ln for ln in text.splitlines() if ln.startswith("class ")]
    blocks = [b.strip() for b in re.split(r"\n(?=operation )", text)]
    return "\n".join(classes + [b for b in blocks if b.split("\n")[0].startswith("operation ")
                                and b.split("\n")[0][len("operation "):] in SAMPLE_OPS])


def measure(name):
    r = json.loads((D.RUNS / f"{name}.json").read_text(encoding="utf-8"))
    d, findings, metrics = D.check_text(D.extract(r["messages"][-1]["content"]), name)
    msgs = [s for st in d.ops.values() for s in st if s["from"] != "System"]
    setters = sum(1 for s in msgs if re.match(r"(set|link|unlink)", s["msg"]))
    return {"operations": len([o for o in d.ops if o in D.OPS]),
            "violations": len([f for f in findings if f[0] in ("K1", "R1", "C1", "E1", "V1")]),
            "setters": round(100 * setters / len(msgs), 1) if msgs else 0.0, "responsibilities": metrics["responsibilities"],
            "ctrl share": metrics["share of controller responsibilities, %"], "controllers": metrics["controllers"]}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys_p, user = D.build("B")
    assert f"-- {D.EXAMPLE}" in user
    user = user.replace(f"-- {D.EXAMPLE}", f"-- Sample assignment of three operations\n{sample()}")
    for t, s in ((0.0, 1), (0.7, 2), (0.7, 3)):
        name = f"Sa-t{t}-s{s}"
        f = D.RUNS / f"{name}.json"
        if not f.exists():
            msgs = [{"role": "system", "content": sys_p}, {"role": "user", "content": user}]
            text, pt, ot, sec = D.ollama(msgs, t, s)
            msgs.append({"role": "assistant", "content": text})
            f.write_text(json.dumps({"cond": "Sa", "messages": msgs, "history": [{"prompt_tokens": pt, "out_tokens": ot, "sec": sec}]},
                                    ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    book = json.loads((ROOT / "chapters/ch08/code/p83/design_eval.json").read_text(encoding="utf-8"))
    keys = {"setters": "setters, %", "responsibilities": "assigned responsibilities", "ctrl share": "share of controllers"}
    rows = {n: {k: r[keys.get(k, k)] for k in ("operations", "violations", "setters", "responsibilities", "ctrl share", "controllers")}
            for r in book for n in [r["run"]] if n.startswith("C-")}
    rows.update({f"Sa-t{t}-s{s}": measure(f"Sa-t{t}-s{s}") for t, s in ((0.0, 1), (0.7, 2), (0.7, 3))})
    print(f"{'run':12} " + " ".join(f"{k:>16}" for k in rows["C-t0.0-s1"]))
    for n, r in rows.items():
        print(f"{n:12} " + " ".join(f"{v:>16}" for v in r.values()))
    for c in ("C-", "Sa-"):
        sel = [r for n, r in rows.items() if n.startswith(c)]
        print(f"mean {c[:-1]:4} " + ", ".join(f"{k} {statistics.mean(r[k] for r in sel):.1f}" for k in sel[0]))


main()

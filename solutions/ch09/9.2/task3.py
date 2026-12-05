"""Exercise 9.2-3. Judge J1 required to build a counterexample first (J1c). The same unique valid candidates."""
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "chapters/ch09/code/p92"))
sys.path.insert(0, str(ROOT / "solutions/common"))
import eval_study as E  # noqa: E402
import llm  # noqa: E402

HERE = Path(__file__).resolve().parent
OLD = "Explain in one or two sentences, then give the verdict."
NEW = ("FIRST try to build a counterexample: a concrete snapshot (objects, attribute values, links) on which the rule and "
       "the candidate give different values. Present it and compute both values. If no such snapshot exists, explain why. "
       "Only then give the verdict.")


def main():
    got = []
    for r in E.unique_valid():
        prompt = E.judge_prompt(r["id"], r["ocl"], "J1")
        assert OLD in prompt
        name = f"j-{r['conf']}-{r['id']}"
        a = llm.ask(HERE, name, prompt.replace(OLD, NEW), seed=1, temperature=0.0, num_predict=1500,
                    num_ctx=8192, system=E.SYSJ)["content"]
        m = re.findall(r"VERDICT:\s*(YES|NO)\b", a.upper())
        got.append((r, m[-1] if m else "?"))
    n = len(got)
    pos = [v for r, v in got if r["ok"]]
    neg = [v for r, v in got if not r["ok"]]
    right = pos.count("YES") + neg.count("NO")
    weak = [v for r, v in got if r["verdict"] == "weaker"]
    print(f"J1c: n={n}, accuracy {right / n:.2f}; false acceptance {neg.count('YES')}/{len(neg)}; "
          f"false rejection {pos.count('NO')}/{len(pos)}; weaker ones accepted {weak.count('YES')}/{len(weak)}; "
          f"no verdict {sum(v == '?' for _, v in got)}")
    book = json.loads((ROOT / "chapters/ch09/code/p92/judge_eval.json").read_text(encoding="utf-8"))["J1_t0.0_s1"]
    print("J1 (section 9.2):", {k: book[k] for k in ("n", "acc", "tp", "fp", "tn", "fn", "unk")})


sys.stdout.reconfigure(encoding="utf-8")
main()

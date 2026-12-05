"""Exercise 7.4-3. Context selection with the path extended by neighbouring classes, one association step.

Strategies S+1 and Sm+1: take the path chosen by `select_path` of section 7.4 (Jaccard or coverage) and add every
class linked to a class of the path by one association. Data types and enumerations are added by `model_text`.
The metrics are those of the 7.4 table: class selection recall, context size, and the number of `qwen3:14b`
answers equivalent to the reference (temperature 0, seed 1, strategy without examples, as S and Sm).
Answers are cached in runs/, so a repeated run does not call the model.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "chapters/ch07/code/p74"))
import ocl_llm as L  # noqa: E402

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
RUNS.mkdir(exist_ok=True)
sys.stdout.reconfigure(encoding="utf-8")

ORIG = L.select_path
NEIGH = {}
for _, a, b, _, _ in L.MODEL.assoc_of:
    NEIGH.setdefault(a, set()).add(b)
    NEIGH.setdefault(b, set()).add(a)


def expand(path):
    out = list(path)
    for c in path:
        for n in sorted(NEIGH.get(c, ())):
            if n not in out:
                out.append(n)
    return tuple(out)


def select(spec, metric):
    return expand(ORIG(spec, metric)[1])


def stats(metric, label):
    rec, size, one = [], [], 0
    for t in L.DATA:
        p = select(t["en"], metric) if label.endswith("+1") else ORIG(t["en"], metric)[1]
        need = set(t["classes"])
        rec.append(len(need & set(p)) / len(need) if need else 1.0)
        size.append(len(L.model_text(p)))
        one += len(p) == 1
    full = len(L.model_text())
    return rec, size, one, full


def run_llm(tag, metric):
    f = RUNS / f"en-{tag}.jsonl"
    done = {r["id"]: r for r in map(json.loads, f.read_text(encoding="utf-8").splitlines())} if f.exists() else {}
    L.select_path = lambda spec, m="jaccard": (0, select(spec, metric))
    try:
        with f.open("a", encoding="utf-8") as out:
            for t in L.DATA:
                if t["id"] in done:
                    continue
                sys_p, user = L.build_prompt(t, "S")
                msgs = [{"role": "system", "content": sys_p}, {"role": "user", "content": user}]
                r = L.ollama(msgs, 0, 1)
                rec = {"id": t["id"], "ocl": L.extract(r["text"]), "raw": r["text"], "prompt_tokens": r["prompt_tokens"],
                       "sec": r["sec"], "rounds": 1, "history": []}
                out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                out.flush()
                done[t["id"]] = rec
    finally:
        L.select_path = ORIG
    return done


def score(done):
    tc = L.typecheck([(t["id"], done[t["id"]]["ocl"]) for t in L.DATA])
    valid, correct, hit = 0, 0, []
    for t in L.DATA:
        ok = tc[t["id"]][0]
        valid += ok
        if ok and L.verdict(L.vector(done[t["id"]]["ocl"]), L.reference()[t["id"]]["vec"]) == "equivalent":
            correct += 1
            hit.append(t["id"])
    return valid, correct, hit


def mcnemar(a, b):
    from math import comb
    x, y = len(a - b), len(b - a)
    n = x + y
    p = min(1.0, 2 * sum(comb(n, k) for k in range(min(x, y) + 1)) / 2 ** n) if n else 1.0
    return x, y, p


def main():
    print("Class selection recall and context size")
    print(f"{'strategy':10} {'recall':>8} {'full':>7} {'one class':>10} {'size, characters':>17} {'% of M':>8}")
    for label, metric in (("S", "jaccard"), ("S+1", "jaccard"), ("Sm", "cover"), ("Sm+1", "cover")):
        rec, size, one, full = stats(metric, label)
        print(f"{label:10} {sum(rec) / 25:8.2f} {sum(r == 1 for r in rec):7} {one:10} "
              f"{sum(size) / 25:17.0f} {100 * sum(size) / 25 / full:7.0f} %")
    print(f"{'M (full)':10} {1.0:8.2f} {25:7} {0:10} {len(L.model_text()):17} {100:7.0f} %")
    print("\nQuality of the qwen3:14b answers (temperature 0, seed 1, no examples)")
    ref = json.loads((ROOT / "chapters/ch07/code/p74/eval_summary.json").read_text(encoding="utf-8"))
    for k in ("en-S", "en-Sm", "en-M"):
        print(f"  {k:8} (section 7.4)  valid {ref[k]['valid']:2}/25, equivalent {ref[k]['correct']:2}/25")
    hits = {}
    for tag, metric in (("S+1", "jaccard"), ("Sm+1", "cover")):
        done = run_llm(tag, metric)
        v, c, hit = score(done)
        toks = sum(d["prompt_tokens"] or 0 for d in done.values()) / 25
        hits[tag] = set(hit)
        print(f"  en-{tag:6} (new)            valid {v:2}/25, equivalent {c:2}/25; mean prompt {toks:.0f} tokens; "
              f"correct: {', '.join(hit)}")
    m_ok = {r["id"] for r in ref["en-M"]["rows"] if r["verdict"] == "equivalent"}
    print(f"\nCorrect with M: {', '.join(sorted(m_ok))}")
    for tag in hits:
        x, y, p = mcnemar(hits[tag], m_ok)
        print(f"  {tag} against M: correct only with {tag} {x}, only with M {y}, exact two-sided p = {p:.2f}")


main()


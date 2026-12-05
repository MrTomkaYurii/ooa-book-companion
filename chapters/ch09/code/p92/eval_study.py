"""Section 9.2. How to evaluate an LLM modelling assistant: similarity metrics, an LLM judge and an oracle.

Data: the OCL candidates of section 7.4 (all configurations x 25 tasks) with verdicts of the snapshot oracle.
  python chapters/ch09/code/p92/eval_study.py metrics        - E1: similarity metrics against the oracle
  python chapters/ch09/code/p92/eval_study.py judge J1|J2 [t] [seed]   - E2: LLM judge (cache in judge/)
  python chapters/ch09/code/p92/eval_study.py judge_eval     - E2: accuracy of the judge
  python chapters/ch09/code/p92/eval_study.py spread         - E3: spread and bootstrap
Ground truth: the oracle verdict "equivalent" (Eclipse OCL + snapshot space of 7.3-7.4).
"""
import collections
import difflib
import json
import random
import re
import statistics
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
P74 = ROOT / "chapters/ch07/code/p74"
sys.path.insert(0, str(P74))
sys.stdout.reconfigure(encoding="utf-8")
import ocl_llm as O  # noqa: E402

HERE = Path(__file__).resolve().parent
JUD = HERE / "judge"
JUD.mkdir(exist_ok=True)
SUM = {k: v for k, v in json.loads((P74 / "eval_summary.json").read_text(encoding="utf-8")).items()
       if isinstance(v, dict) and "rows" in v}
TASKS = {t["id"]: t for t in O.DATA}
REFS = O.reference()


def ref_body(tid):
    return O.body_only(REFS[tid]["text"])


def rows():
    out = []
    for conf, v in SUM.items():
        for r in v["rows"]:
            out.append({"conf": conf, **r, "ok": r["verdict"] == "equivalent"})
    return out


# ------------------------------------------------------------------------- similarity metrics
def toks(s):
    return re.findall(r"[^\W\d]\w*|\d+|->|<=|>=|<>|[=<>+*/-]", s)


def jaccard(a, b):
    x, y = set(toks(a)), set(toks(b))
    return len(x & y) / len(x | y) if x | y else 0.0


def seqratio(a, b):
    return difflib.SequenceMatcher(None, re.sub(r"\s+", " ", a), re.sub(r"\s+", " ", b)).ratio()


def bleu2(a, b):
    """Simplified BLEU (1-2-grams, no length penalty) over tokens, as in code generation studies."""
    ca, cb = toks(a), toks(b)
    if not ca or not cb:
        return 0.0
    p = []
    for n in (1, 2):
        ga = collections.Counter(tuple(ca[i:i + n]) for i in range(len(ca) - n + 1))
        gb = collections.Counter(tuple(cb[i:i + n]) for i in range(len(cb) - n + 1))
        tot = sum(ga.values())
        p.append((sum(min(c, gb[g]) for g, c in ga.items()) + 1) / (tot + 1))
    return (p[0] * p[1]) ** 0.5


METRICS = {"trigram cosine": lambda a, b: O.trigram_cos(a, b), "token Jaccard": jaccard,
           "difflib": seqratio, "BLEU-2": bleu2}


def auc(scores, labels):
    pos = [s for s, l in zip(scores, labels) if l]
    neg = [s for s, l in zip(scores, labels) if not l]
    if not pos or not neg:
        return float("nan")
    w = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return w / (len(pos) * len(neg))


def best_thr(scores, labels):
    best = (0, 0)
    for t in sorted(set(scores)):
        acc = sum((s >= t) == l for s, l in zip(scores, labels)) / len(labels)
        best = max(best, (acc, t))
    return best


def kendall(x, y):
    c = d = 0
    n = len(x)
    for i in range(n):
        for j in range(i + 1, n):
            s = (x[i] - x[j]) * (y[i] - y[j])
            c += s > 0
            d += s < 0
    return (c - d) / (c + d) if c + d else 0.0


def cmd_metrics():
    R = rows()
    for r in R:
        cb, rb = O.body_only(r["ocl"]), ref_body(r["id"])
        for m, f in METRICS.items():
            r[m] = round(f(cb, rb), 3)
    out, res = [], {"n": len(R), "valid": sum(r["valid"] for r in R), "ok": sum(r["ok"] for r in R), "metrics": {}}
    out.append(f"Candidates {len(R)}, valid {res['valid']}, equivalent {res['ok']}")
    V = [r for r in R if r["valid"]]
    for m in METRICS:
        a_all = auc([r[m] for r in R], [r["ok"] for r in R])
        a_val = auc([r[m] for r in V], [r["ok"] for r in V])
        acc, thr = best_thr([r[m] for r in V], [r["ok"] for r in V])
        base = max(sum(r["ok"] for r in V), len(V) - sum(r["ok"] for r in V)) / len(V)
        hi_wrong = [r for r in V if r[m] >= thr and not r["ok"]]
        lo_right = [r for r in V if r[m] < thr and r["ok"]]
        confs = list(SUM)
        mean_sim = [statistics.mean(r[m] for r in R if r["conf"] == c) for c in confs]
        corr = [statistics.mean(r["ok"] for r in R if r["conf"] == c) for c in confs]
        tau = kendall(mean_sim, corr)
        res["metrics"][m] = {"auc_all": round(a_all, 3), "auc_valid": round(a_val, 3), "thr": thr, "acc": round(acc, 3),
                             "base": round(base, 3), "hi_wrong": len(hi_wrong), "lo_right": len(lo_right),
                             "tau_confs": round(tau, 3),
                             "mean_ok": round(statistics.mean(r[m] for r in V if r["ok"]), 3),
                             "mean_bad": round(statistics.mean(r[m] for r in V if not r["ok"]), 3)}
        out.append(f"{m:22} AUC all {a_all:.3f}  AUC valid {a_val:.3f}  threshold {thr:.2f} -> accuracy {acc:.3f} "
                   f"(baseline {base:.3f}); similar-wrong {len(hi_wrong)}, dissimilar-correct {len(lo_right)}; "
                   f"tau of configurations {tau:.2f}; mean correct/wrong {res['metrics'][m]['mean_ok']}/{res['metrics'][m]['mean_bad']}")
    # examples "similar but wrong" with the highest similarity
    m0 = "trigram cosine"
    ex = sorted([r for r in V if not r["ok"]], key=lambda r: -r[m0])[:8]
    ex2 = sorted([r for r in V if r["ok"]], key=lambda r: r[m0])[:5]
    out.append("\nMost similar wrong ones:")
    for r in ex:
        out.append(f"  {r['conf']:14} {r['id']:4} {r['verdict']:10} {r[m0]:.2f}  {O.body_only(r['ocl'])[:120]}")
        out.append(f"  {'':14} reference:       {ref_body(r['id'])[:120]}")
    out.append("\nLeast similar correct ones:")
    for r in ex2:
        out.append(f"  {r['conf']:14} {r['id']:4} {r[m0]:.2f}  {O.body_only(r['ocl'])[:120]}")
        out.append(f"  {'':14} reference:  {ref_body(r['id'])[:120]}")
    # by configuration
    out.append("\nConfiguration: correct / mean trigram similarity / BLEU-2")
    res["confs"] = {}
    for c in SUM:
        rc = [r for r in R if r["conf"] == c]
        res["confs"][c] = {"ok": sum(r["ok"] for r in rc), "sim": round(statistics.mean(r[m0] for r in rc), 3),
                           "bleu": round(statistics.mean(r["BLEU-2"] for r in rc), 3),
                           "valid": sum(r["valid"] for r in rc)}
        out.append(f"  {c:14} {res['confs'][c]['ok']:2}/25  {res['confs'][c]['sim']:.3f}  {res['confs'][c]['bleu']:.3f}")
    (HERE / "metrics.json").write_text(json.dumps({"summary": res, "rows": R}, ensure_ascii=False, indent=1),
                                       encoding="utf-8")
    (HERE / "metrics.txt").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


# ----------------------------------------------------------------------------- LLM judge
SYSJ = ("You are an experienced analyst and OCL expert. You assess whether an OCL expression correctly conveys a rule. "
        "The last line of the answer is \"VERDICT: YES\" or \"VERDICT: NO\".")


def judge_prompt(tid, cand, mode):
    t = TASKS[tid]
    p = f"Class model:\n```plantuml\n{O.model_text()}\n```\nRule (natural language): {t['en']}\n"
    if mode == "J2":
        p += f"Reference expression of the analyst:\n```ocl\n{ref_body(tid)}\n```\n"
    p += (f"Candidate:\n```ocl\n{O.body_only(cand)}\n```\n"
          "Does the candidate convey exactly this rule (neither weaker nor stronger) on all admissible states of the model? "
          "Explain in one or two sentences, then give the verdict.")
    return p


def ask(prompt, t, seed):
    body = {"model": "qwen3:14b", "stream": False, "think": False,
            "messages": [{"role": "system", "content": SYSJ}, {"role": "user", "content": prompt}],
            "options": {"temperature": t, "seed": seed, "num_ctx": 8192, "num_predict": 400}}
    for att in range(6):
        try:
            req = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode(),
                                         {"Content-Type": "application/json"})
            d = json.loads(urllib.request.urlopen(req, timeout=600).read())
            return d["message"]["content"], round(d.get("total_duration", 0) / 1e9, 2)
        except OSError:
            time.sleep(20)
    raise SystemExit("Ollama is not available")


def unique_valid():
    seen, out = set(), []
    for r in rows():
        if not r["valid"]:
            continue
        k = (r["id"], re.sub(r"\s+", " ", O.body_only(r["ocl"])))
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out


def cmd_judge(mode, t=0.0, seed=1, limit=None):
    f = JUD / f"{mode}_t{t}_s{seed}.jsonl"
    done = set()
    if f.exists():
        done = {json.loads(l)["key"] for l in f.read_text(encoding="utf-8").splitlines() if l.strip()}
    U = unique_valid()
    if limit:
        random.Random(7).shuffle(U)
        U = U[:limit]
    with f.open("a", encoding="utf-8") as fh:
        for i, r in enumerate(U):
            key = f"{r['conf']}|{r['id']}"
            if key in done:
                continue
            ans, sec = ask(judge_prompt(r["id"], r["ocl"], mode), t, seed)
            m = re.findall(r"VERDICT:\s*(YES|NO)\b", ans.upper())
            v = m[-1] if m else "?"
            fh.write(json.dumps({"key": key, "id": r["id"], "ok": r["ok"], "verdict_oracle": r["verdict"],
                                 "judge": v, "sec": sec, "answer": ans}, ensure_ascii=False) + "\n")
            fh.flush()
            print(i, key, r["verdict"], "→", v, sec, flush=True)


def cmd_judge_eval():
    out, res = [], {}
    for f in sorted(JUD.glob("*.jsonl")):
        L = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        tp = sum(l["judge"] == "YES" and l["ok"] for l in L)
        fp = sum(l["judge"] == "YES" and not l["ok"] for l in L)
        tn = sum(l["judge"] == "NO" and not l["ok"] for l in L)
        fn = sum(l["judge"] == "NO" and l["ok"] for l in L)
        unk = sum(l["judge"] == "?" for l in L)
        n = len(L)
        pos, neg = tp + fn, fp + tn
        by_v = collections.Counter((l["verdict_oracle"], l["judge"]) for l in L)
        res[f.stem] = {"n": n, "tp": tp, "fp": fp, "tn": tn, "fn": fn, "unk": unk,
                       "acc": round((tp + tn) / n, 3) if n else 0,
                       "far": round(fp / neg, 3) if neg else 0, "frr": round(fn / pos, 3) if pos else 0,
                       "by_verdict": {f"{a}→{b}": c for (a, b), c in sorted(by_v.items())},
                       "sec": round(statistics.mean(l["sec"] for l in L), 1) if L else 0}
        out.append(f"{f.stem}: n={n} accuracy {res[f.stem]['acc']}  false acceptance {fp}/{neg} ({res[f.stem]['far']})  "
                   f"false rejection {fn}/{pos} ({res[f.stem]['frr']})  no verdict {unk}; {res[f.stem]['by_verdict']}")
    # agreement of two runs of J1
    fa, fb = JUD / "J1_t0.0_s1.jsonl", JUD / "J1_t0.7_s2.jsonl"
    if fa.exists() and fb.exists():
        A = {json.loads(l)["key"]: json.loads(l)["judge"] for l in fa.read_text(encoding="utf-8").splitlines() if l.strip()}
        B = {json.loads(l)["key"]: json.loads(l)["judge"] for l in fb.read_text(encoding="utf-8").splitlines() if l.strip()}
        common = set(A) & set(B)
        agree = sum(A[k] == B[k] for k in common)
        out.append(f"Stability of J1 (t0 vs t0.7): agreement {agree}/{len(common)}")
        res["stability_J1"] = [agree, len(common)]
    (HERE / "judge_eval.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / "judge_eval.txt").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


# ------------------------------------------------------------------------- spread and bootstrap
def boot(vals, B=5000, seed=3):
    rnd = random.Random(seed)
    ms = sorted(statistics.mean(rnd.choice(vals) for _ in vals) for _ in range(B))
    return ms[int(0.025 * B)], ms[int(0.975 * B)]


def cmd_spread():
    R = rows()
    out, res = [], {}
    for c in SUM:
        v = [int(r["ok"]) for r in R if r["conf"] == c]
        lo, hi = boot(v)
        res[c] = {"p": round(statistics.mean(v), 3), "lo": round(lo, 3), "hi": round(hi, 3)}
        out.append(f"{c:14} share {res[c]['p']:.2f}  95 % CI [{lo:.2f}; {hi:.2f}]")
    # repeats of en-P: between runs
    reps = ["en-P", "en-P-t0.7-s1", "en-P-t0.7-s2", "en-P-t0.7-s3"]
    per_task = collections.defaultdict(list)
    for r in R:
        if r["conf"] in reps:
            per_task[r["id"]].append(int(r["ok"]))
    stable = sum(len(set(v)) == 1 for v in per_task.values())
    out.append(f"en-P, 4 runs: stable tasks {stable}/25; correct {[sum(int(r['ok']) for r in R if r['conf']==c) for c in reps]}")
    res["en-P_stable"] = stable
    # paired comparison of strategies: do P and R, R and RA differ (sign test over tasks)
    def paired(a, b):
        A = {r["id"]: int(r["ok"]) for r in R if r["conf"] == a}
        B = {r["id"]: int(r["ok"]) for r in R if r["conf"] == b}
        w = sum(B[k] > A[k] for k in A)
        l = sum(B[k] < A[k] for k in A)
        n = w + l
        from math import comb
        p = sum(comb(n, i) for i in range(0, min(w, l) + 1)) * 2 / 2 ** n if n else 1.0
        return w, l, min(1.0, p)
    for a, b in [("en-M", "en-P"), ("en-P", "en-R"), ("en-R", "en-RA")]:
        w, l, p = paired(a, b)
        res[f"{a}→{b}"] = {"better": w, "worse": l, "p": round(p, 3)}
        out.append(f"{a} -> {b}: better in {w}, worse in {l} tasks; sign test p = {p:.3f}")
    (HERE / "spread.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / "spread.txt").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "metrics":
        cmd_metrics()
    elif a[0] == "judge":
        cmd_judge(a[1], float(a[2]) if len(a) > 2 else 0.0, int(a[3]) if len(a) > 3 else 1,
                  int(a[4]) if len(a) > 4 else None)
    elif a[0] == "judge_eval":
        cmd_judge_eval()
    elif a[0] == "spread":
        cmd_spread()

"""FOR UKRAINIAN TEXT: a recorded experiment with Ukrainian prompts and the Ukrainian model (frozen -uk folders).
Prompts, facts of the reference and messages are Ukrainian.

Підрозділ 9.2. Як оцінювати LLM-асистента моделювання: метрики схожості, LLM-суддя й оракул.

Дані: 350 кандидатів OCL з підрозділу 7.4 (14 конфігурацій × 25 завдань) з вердиктами оракула знімків.
  python chapters/ch09/code/p92/eval_study.py metrics        — Е1: метрики схожості проти оракула
  python chapters/ch09/code/p92/eval_study.py judge J1|J2 [t] [seed]   — Е2: LLM-суддя (кеш у judge/)
  python chapters/ch09/code/p92/eval_study.py judge_eval     — Е2: точність судді
  python chapters/ch09/code/p92/eval_study.py spread         — Е3: розкид і бутстреп
Істина: вердикт оракула «еквівалентне» (Eclipse OCL + простір знімків 7.3–7.4).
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
            out.append({"conf": conf, **r, "ok": r["verdict"] == "еквівалентне"})
    return out


# ------------------------------------------------------------------------- метрики схожості
def toks(s):
    return re.findall(r"[^\W\d][\wʼ]*|\d+|->|<=|>=|<>|[=<>+*/-]", s)


def jaccard(a, b):
    x, y = set(toks(a)), set(toks(b))
    return len(x & y) / len(x | y) if x | y else 0.0


def seqratio(a, b):
    return difflib.SequenceMatcher(None, re.sub(r"\s+", " ", a), re.sub(r"\s+", " ", b)).ratio()


def bleu2(a, b):
    """Спрощений BLEU (1–2-грами, без штрафу за довжину) над токенами — як у працях з генерування коду."""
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


METRICS = {"тріграмна косинусна": lambda a, b: O.trigram_cos(a, b), "Жаккар токенів": jaccard,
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
    out.append(f"Кандидатів {len(R)}, дійсних {res['valid']}, еквівалентних {res['ok']}")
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
        out.append(f"{m:22} AUC усі {a_all:.3f}  AUC дійсні {a_val:.3f}  поріг {thr:.2f} → точність {acc:.3f} "
                   f"(база {base:.3f}); схожі-хибні {len(hi_wrong)}, несхожі-правильні {len(lo_right)}; "
                   f"τ конфігурацій {tau:.2f}; середнє прав./хибн. {res['metrics'][m]['mean_ok']}/{res['metrics'][m]['mean_bad']}")
    # приклади «схожий, але хибний» з найвищою схожістю
    m0 = "тріграмна косинусна"
    ex = sorted([r for r in V if not r["ok"]], key=lambda r: -r[m0])[:8]
    ex2 = sorted([r for r in V if r["ok"]], key=lambda r: r[m0])[:5]
    out.append("\nНайсхожіші хибні:")
    for r in ex:
        out.append(f"  {r['conf']:14} {r['id']:4} {r['verdict']:10} {r[m0]:.2f}  {O.body_only(r['ocl'])[:120]}")
        out.append(f"  {'':14} еталон:          {ref_body(r['id'])[:120]}")
    out.append("\nНайменш схожі правильні:")
    for r in ex2:
        out.append(f"  {r['conf']:14} {r['id']:4} {r[m0]:.2f}  {O.body_only(r['ocl'])[:120]}")
        out.append(f"  {'':14} еталон:     {ref_body(r['id'])[:120]}")
    # за конфігураціями
    out.append("\nКонфігурація: правильних / середня тріграмна схожість / BLEU-2")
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


# ----------------------------------------------------------------------------- LLM-суддя
SYSJ = ("Ти — досвідчений аналітик і експерт з OCL. Оцінюєш, чи правильно вираз OCL передає правило. "
        "Відповідай українською. Останній рядок відповіді — «ВЕРДИКТ: ТАК» або «ВЕРДИКТ: НІ».")


def judge_prompt(tid, cand, mode):
    t = TASKS[tid]
    p = f"Модель класів:\n```plantuml\n{O.model_text()}\n```\nПравило (природною мовою): {t['uk']}\n"
    if mode == "J2":
        p += f"Еталонний вираз аналітика:\n```ocl\n{ref_body(tid)}\n```\n"
    p += (f"Кандидат:\n```ocl\n{O.body_only(cand)}\n```\n"
          "Чи передає кандидат саме це правило (не слабше й не сильніше) на всіх допустимих станах моделі? "
          "Поясни одним-двома реченнями, потім дай вердикт.")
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
    raise SystemExit("Ollama недоступна")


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
            m = re.findall(r"ВЕРДИКТ:\s*(ТАК|НІ)", ans.upper())
            v = m[-1] if m else "?"
            fh.write(json.dumps({"key": key, "id": r["id"], "ok": r["ok"], "verdict_oracle": r["verdict"],
                                 "judge": v, "sec": sec, "answer": ans}, ensure_ascii=False) + "\n")
            fh.flush()
            print(i, key, r["verdict"], "→", v, sec, flush=True)


def cmd_judge_eval():
    out, res = [], {}
    for f in sorted(JUD.glob("*.jsonl")):
        L = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        tp = sum(l["judge"] == "ТАК" and l["ok"] for l in L)
        fp = sum(l["judge"] == "ТАК" and not l["ok"] for l in L)
        tn = sum(l["judge"] == "НІ" and not l["ok"] for l in L)
        fn = sum(l["judge"] == "НІ" and l["ok"] for l in L)
        unk = sum(l["judge"] == "?" for l in L)
        n = len(L)
        pos, neg = tp + fn, fp + tn
        by_v = collections.Counter((l["verdict_oracle"], l["judge"]) for l in L)
        res[f.stem] = {"n": n, "tp": tp, "fp": fp, "tn": tn, "fn": fn, "unk": unk,
                       "acc": round((tp + tn) / n, 3) if n else 0,
                       "far": round(fp / neg, 3) if neg else 0, "frr": round(fn / pos, 3) if pos else 0,
                       "by_verdict": {f"{a}→{b}": c for (a, b), c in sorted(by_v.items())},
                       "sec": round(statistics.mean(l["sec"] for l in L), 1) if L else 0}
        out.append(f"{f.stem}: n={n} точність {res[f.stem]['acc']}  хибне прийняття {fp}/{neg} ({res[f.stem]['far']})  "
                   f"хибне відхилення {fn}/{pos} ({res[f.stem]['frr']})  без вердикту {unk}; {res[f.stem]['by_verdict']}")
    # узгодженість двох прогонів J1
    fa, fb = JUD / "J1_t0.0_s1.jsonl", JUD / "J1_t0.7_s2.jsonl"
    if fa.exists() and fb.exists():
        A = {json.loads(l)["key"]: json.loads(l)["judge"] for l in fa.read_text(encoding="utf-8").splitlines() if l.strip()}
        B = {json.loads(l)["key"]: json.loads(l)["judge"] for l in fb.read_text(encoding="utf-8").splitlines() if l.strip()}
        common = set(A) & set(B)
        agree = sum(A[k] == B[k] for k in common)
        out.append(f"Стабільність J1 (t0 vs t0.7): збіг {agree}/{len(common)}")
        res["stability_J1"] = [agree, len(common)]
    (HERE / "judge_eval.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / "judge_eval.txt").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


# ------------------------------------------------------------------------- розкид і бутстреп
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
        out.append(f"{c:14} частка {res[c]['p']:.2f}  95 % ДІ [{lo:.2f}; {hi:.2f}]")
    # повтори uk-П: між прогонами
    reps = ["uk-П", "uk-П-t0.7-s1", "uk-П-t0.7-s2", "uk-П-t0.7-s3"]
    per_task = collections.defaultdict(list)
    for r in R:
        if r["conf"] in reps:
            per_task[r["id"]].append(int(r["ok"]))
    stable = sum(len(set(v)) == 1 for v in per_task.values())
    out.append(f"uk-П, 4 прогони: стабільних завдань {stable}/25; правильних {[sum(int(r['ok']) for r in R if r['conf']==c) for c in reps]}")
    res["uk-П_stable"] = stable
    # парне порівняння стратегій: чи відрізняються П і Р, Р і РА (знаковий тест за завданнями)
    def paired(a, b):
        A = {r["id"]: int(r["ok"]) for r in R if r["conf"] == a}
        B = {r["id"]: int(r["ok"]) for r in R if r["conf"] == b}
        w = sum(B[k] > A[k] for k in A)
        l = sum(B[k] < A[k] for k in A)
        n = w + l
        from math import comb
        p = sum(comb(n, i) for i in range(0, min(w, l) + 1)) * 2 / 2 ** n if n else 1.0
        return w, l, min(1.0, p)
    for a, b in [("uk-М", "uk-П"), ("uk-П", "uk-Р"), ("uk-Р", "uk-РА"), ("uk-П", "en-П")]:
        w, l, p = paired(a, b)
        res[f"{a}→{b}"] = {"кращих": w, "гірших": l, "p": round(p, 3)}
        out.append(f"{a} → {b}: краще в {w}, гірше в {l} завданнях; знаковий тест p = {p:.3f}")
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

"""Exercise 7.4-2. Unambiguous wordings of I3, D1a, T1, G5 and a repeat of strategy P.

The new specifications replace only these four lines of the prompt; the other 21 tasks are unchanged.
Strategy P, temperature 0, seed 1 - as in section 7.4, so the comparison with its table is correct. To separate
the effect of wording from chance, every new specification is also run with seeds 2 and 3 at temperature 0.7
(as in the stability study of 7.4). Answers are cached in runs/.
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

NEW = {
    "I3": "The price of an order line (its money amount) is non-negative: it equals zero or is greater than zero.",
    "D1a": "If the actual time of a delivery is recorded, it is strictly later than the order creation time (not equal to it).",
    "T1": "The planned delivery time is strictly later than the order creation time (not equal to it).",
    "G5": ("If an order is not paid in cash, has left the status 'created' and is not cancelled, then the sum of the "
           "payments of kind 'payment' of this order (payments of kind 'refund' are not counted) equals the order total."),
}
ONLY = list(NEW)


def run(tag, temp, seed):
    f = RUNS / f"{tag}.jsonl"
    done = {r["id"]: r for r in map(json.loads, f.read_text(encoding="utf-8").splitlines())} if f.exists() else {}
    with f.open("a", encoding="utf-8") as out:
        for t in L.DATA:
            if t["id"] not in NEW or t["id"] in done:
                continue
            t2 = dict(t, en=NEW[t["id"]])
            sys_p, user = L.build_prompt(t2, "P")
            r = L.ollama([{"role": "system", "content": sys_p}, {"role": "user", "content": user}], temp, seed)
            rec = {"id": t["id"], "ocl": L.extract(r["text"]), "raw": r["text"], "rounds": 1, "history": []}
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out.flush()
            done[t["id"]] = rec
    return done


def verdicts(done):
    ids = [i for i in ONLY if i in done]
    tc = L.typecheck([(i, done[i]["ocl"]) for i in ids])
    out = {}
    for i in ids:
        out[i] = L.evaluate_one(done[i]["ocl"], i) if tc[i][0] else "invalid"
    return out


def main():
    ref = json.loads((ROOT / "chapters/ch07/code/p74/eval_summary.json").read_text(encoding="utf-8"))
    old = {r["id"]: r["verdict"] for r in ref["en-P"]["rows"]}
    runs = {"t0.0-s1": run("en-P-new", 0, 1), "t0.7-s2": run("en-P-new-t0.7-s2", 0.7, 2),
            "t0.7-s3": run("en-P-new-t0.7-s3", 0.7, 3)}
    vs = {k: verdicts(v) for k, v in runs.items()}
    print(f"{'':4} {'section 7.4':14} {'new (t0 s1)':16} {'t0.7 s2':14} {'t0.7 s3':14}")
    for i in ONLY:
        print(f"{i:4} {old[i]:14} {vs['t0.0-s1'][i]:16} {vs['t0.7-s2'][i]:14} {vs['t0.7-s3'][i]:14}")
    ok = lambda d: sum(v == "equivalent" for v in d.values())
    was = sum(old[i] == "equivalent" for i in ONLY)
    print(f"\nCorrect of 4: section 7.4 {was}, new wording {ok(vs['t0.0-s1'])}; "
          f"seeds 2 and 3: {ok(vs['t0.7-s2'])} and {ok(vs['t0.7-s3'])}")
    base = sum(v == "equivalent" for v in old.values())
    print(f"Total of 25: section 7.4 {base}, with the new wordings {base - was + ok(vs['t0.0-s1'])}")
    print("\nAnswers (t0, s1):")
    for i in ONLY:
        print(f"  {i}: {runs['t0.0-s1'][i]['ocl']}")


main()

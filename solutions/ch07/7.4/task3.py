"""FOR UKRAINIAN TEXT: recorded LLM experiment on the Ukrainian model and specifications.

Завдання 7.4-3. Відбір контексту з розширенням шляху сусідніми класами на один крок асоціації.

Стратегії Ш+1 і Шп+1: беремо шлях, вибраний `select_path` книги (Jaccard або покриття), і додаємо всі класи,
повʼязані з класами шляху однією асоціацією. Типи даних і переліки додає `model_text`, як і раніше.
Метрики — ті самі, що в табл. 7.35: повнота відбору класів, розмір контексту, а також кількість еквівалентних
еталону відповідей `qwen3:14b` (температура 0, зерно 1, стратегія без прикладів — як Ш і Шп у книзі).
Відповіді кешуються в runs/, тож повторний запуск модель не викликає.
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


def stats(metric, label, lang="uk"):
    rec, size, one = [], [], 0
    for t in L.DATA:
        p = select(t[lang], metric) if label.endswith("+1") else ORIG(t[lang], metric)[1]
        need = set(t["класи"])
        rec.append(len(need & set(p)) / len(need) if need else 1.0)
        size.append(len(L.model_text(p)))
        one += len(p) == 1
    full = len(L.model_text())
    return rec, size, one, full


def run_llm(tag, metric):
    f = RUNS / f"uk-{tag}.jsonl"
    done = {r["id"]: r for r in map(json.loads, f.read_text(encoding="utf-8").splitlines())} if f.exists() else {}
    L.select_path = lambda spec, m="jaccard": (0, select(spec, metric))
    try:
        with f.open("a", encoding="utf-8") as out:
            for t in L.DATA:
                if t["id"] in done:
                    continue
                sys_p, user = L.build_prompt(t, "uk", "Ш")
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
        if ok and L.verdict(L.vector(done[t["id"]]["ocl"]), L.reference()[t["id"]]["vec"]) == "еквівалентне":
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
    print("Повнота відбору класів і розмір контексту (українські специфікації)")
    print(f"{'стратегія':10} {'повнота':>8} {'повних':>7} {'один клас':>10} {'розмір, символів':>17} {'% від М':>8}")
    for label, metric in (("Ш", "jaccard"), ("Ш+1", "jaccard"), ("Шп", "cover"), ("Шп+1", "cover")):
        rec, size, one, full = stats(metric, label)
        print(f"{label:10} {sum(rec) / 25:8.2f} {sum(r == 1 for r in rec):7} {one:10} "
              f"{sum(size) / 25:17.0f} {100 * sum(size) / 25 / full:7.0f} %")
    print(f"{'М (повна)':10} {1.0:8.2f} {25:7} {0:10} {len(L.model_text()):17} {100:7.0f} %")
    print("\nЯкість відповідей qwen3:14b (температура 0, зерно 1, без прикладів)")
    ref = json.loads((ROOT / "chapters/ch07/code/p74/eval_summary.json").read_text(encoding="utf-8"))
    for k in ("uk-Ш", "uk-Шп", "uk-М"):
        print(f"  {k:8} (з книги)  дійсних {ref[k]['valid']:2}/25, еквівалентних {ref[k]['correct']:2}/25")
    hits = {}
    for tag, metric in (("Ш+1", "jaccard"), ("Шп+1", "cover")):
        done = run_llm(tag, metric)
        v, c, hit = score(done)
        toks = sum(d["prompt_tokens"] or 0 for d in done.values()) / 25
        hits[tag] = set(hit)
        print(f"  uk-{tag:6} (нове)      дійсних {v:2}/25, еквівалентних {c:2}/25; середній запит {toks:.0f} лексем; "
              f"правильні: {', '.join(hit)}")
    m_ok = {r["id"] for r in ref["uk-М"]["rows"] if r["verdict"] == "еквівалентне"}
    print(f"\nПравильні М: {', '.join(sorted(m_ok))}")
    for tag in hits:
        x, y, p = mcnemar(hits[tag], m_ok)
        print(f"  {tag} проти М: лише {tag} правильні {x}, лише М правильні {y}, точний двобічний p = {p:.2f}")


main()


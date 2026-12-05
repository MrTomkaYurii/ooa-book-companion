"""FOR UKRAINIAN TEXT: recorded LLM experiment on the Ukrainian model and specifications.

Завдання 7.4-2. Однозначні формулювання І3, Д1а, Т1, Ж5 і повтор стратегії П.

Нові українські специфікації замінюють у запиті лише ці чотири рядки; решта 21 завдання не змінюється.
Стратегія П, температура 0, зерно 1 — як у книзі, тож порівняння з табл. 7.40 коректне. Щоб відокремити
вплив формулювання від випадковості, кожна нова специфікація прогнана ще з зернами 2 і 3 за температури 0,7
(як у стабільності книги). Відповіді кешуються в runs/.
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
    "І3": "Ціна позиції замовлення (її грошова сума) невідʼємна: дорівнює нулю або більша за нуль.",
    "Д1а": "Якщо для доставки зафіксовано фактичний час, він строго пізніший за час створення замовлення (не збігається з ним).",
    "Т1": "Плановий час доставки строго пізніший за час створення замовлення (не збігається з ним).",
    "Ж5": ("Якщо замовлення оплачується не готівкою, вийшло зі статусу «створено» і не скасоване, то сума платежів "
           "виду «оплата» цього замовлення (платежі виду «повернення» не враховуються) дорівнює сумі замовлення."),
}
ONLY = list(NEW)


def run(tag, temp, seed):
    f = RUNS / f"{tag}.jsonl"
    done = {r["id"]: r for r in map(json.loads, f.read_text(encoding="utf-8").splitlines())} if f.exists() else {}
    with f.open("a", encoding="utf-8") as out:
        for t in L.DATA:
            if t["id"] not in NEW or t["id"] in done:
                continue
            t2 = dict(t, uk=NEW[t["id"]])
            sys_p, user = L.build_prompt(t2, "uk", "П")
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
        out[i] = L.evaluate_one(done[i]["ocl"], i) if tc[i][0] else "недійсне"
    return out


def main():
    ref = json.loads((ROOT / "chapters/ch07/code/p74/eval_summary.json").read_text(encoding="utf-8"))
    old = {c: {r["id"]: r["verdict"] for r in ref[c]["rows"]} for c in ("uk-П", "en-П")}
    runs = {"t0.0-s1": run("uk-П-нові", 0, 1), "t0.7-s2": run("uk-П-нові-t0.7-s2", 0.7, 2),
            "t0.7-s3": run("uk-П-нові-t0.7-s3", 0.7, 3)}
    vs = {k: verdicts(v) for k, v in runs.items()}
    print(f"{'':4} {'книга uk':14} {'книга en':14} {'нове uk (t0 s1)':16} {'t0.7 s2':14} {'t0.7 s3':14}")
    for i in ONLY:
        print(f"{i:4} {old['uk-П'][i]:14} {old['en-П'][i]:14} {vs['t0.0-s1'][i]:16} {vs['t0.7-s2'][i]:14} {vs['t0.7-s3'][i]:14}")
    ok = lambda d: sum(v == "еквівалентне" for v in d.values())
    print(f"\nПравильних із 4: книга uk {sum(old['uk-П'][i] == 'еквівалентне' for i in ONLY)}, "
          f"книга en {sum(old['en-П'][i] == 'еквівалентне' for i in ONLY)}, нове uk {ok(vs['t0.0-s1'])}; "
          f"із зерен 2 і 3: {ok(vs['t0.7-s2'])} і {ok(vs['t0.7-s3'])}")
    base_uk = sum(v == "еквівалентне" for v in old["uk-П"].values())
    base_en = sum(v == "еквівалентне" for v in old["en-П"].values())
    new_total = base_uk - sum(old["uk-П"][i] == "еквівалентне" for i in ONLY) + ok(vs["t0.0-s1"])
    print(f"Усього з 25: uk книги {base_uk}, en книги {base_en}, uk із новими формулюваннями {new_total}")
    print("\nВідповіді (t0, s1):")
    for i in ONLY:
        print(f"  {i}: {runs['t0.0-s1'][i]['ocl']}")


main()

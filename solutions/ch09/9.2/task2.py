"""FOR UKRAINIAN TEXT: recorded experiment on the Ukrainian model, prompts and answers.

Завдання 9.2-2. Знімки-контрприклади для пʼяти хибних кандидатів з найвищою тріграмною схожістю."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "chapters/ch07/code/p74"))
import ocl_llm as O  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
rows = json.loads((ROOT / "chapters/ch09/code/p92-uk/metrics.json").read_text(encoding="utf-8"))["rows"]
refs, worlds = O.reference(), O.worlds()
picked, seen = [], set()
for r in sorted((r for r in rows if r["valid"] and not r["ok"]), key=lambda r: -r["тріграмна косинусна"]):
    if r["id"] not in seen:
        seen.add(r["id"])
        picked.append(r)
    if len(picked) == 5:
        break


def describe(w):
    out = []
    for oid, o in w.objs.items():
        if o["cls"] in ("Замовлення", "ПозиціяЗамовлення", "Платіж", "Доставка"):
            a = {k: (v.get("сума", v.get("значення", v)) if isinstance(v, dict) else v) for k, v in o["attrs"].items() if k != "адреса"}
            out.append(f"    {oid}:{o['cls']} {a}")
    return "\n".join(out)


for r in picked:
    vec, ref = O.vector(r["ocl"]), refs[r["id"]]["vec"]
    i = O.counterexample(vec, ref)
    print(f"\n{r['id']} ({r['conf']}), схожість {r['тріграмна косинусна']}, вердикт «{r['verdict']}»")
    print("  кандидат:", " ".join(O.body_only(r["ocl"]).split()))
    print("  еталон:  ", " ".join(O.body_only(refs[r["id"]]["text"]).split()))
    print(f"  знімок №{i}: кандидат {vec[i]}, еталон {ref[i]}")
    print(describe(worlds[i]))

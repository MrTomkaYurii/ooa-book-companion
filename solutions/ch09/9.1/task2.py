"""FOR UKRAINIAN TEXT: recorded experiment on the Ukrainian model, prompts and answers.

Завдання 9.1-2. Дослід 8.3, умова В, зі зразком розподілу трьох операцій замість правил GRASP (умова Зр).

Зразок узято з проєкту v2 книги (design_v2_grasp.grasp). Прогони як у книзі: t=0 зерно 1; t=0,7 зерна 2 і 3.
"""
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "chapters/ch08/code/p83-uk"))
import llm_design as D  # noqa: E402

HERE = Path(__file__).resolve().parent
D.RUNS = HERE / "runs"
D.RUNS.mkdir(exist_ok=True)
SAMPLE_OPS = ("оформитиЗамовлення", "платіжПідтверджено", "прийнятиПризначення")


def sample():
    text = (ROOT / "chapters/ch08/code/p81-uk/design_v2_grasp.grasp").read_text(encoding="utf-8")
    classes = [ln for ln in text.splitlines() if ln.startswith("клас ")]
    blocks = [b.strip() for b in re.split(r"\n(?=операція )", text)]
    return "\n".join(classes + [b for b in blocks if b.split("\n")[0][len("операція "):] in SAMPLE_OPS])


def measure(name):
    r = json.loads((D.RUNS / f"{name}.json").read_text(encoding="utf-8"))
    d, findings, metrics = D.check_text(D.extract(r["messages"][-1]["content"]), name)
    msgs = [s for st in d.ops.values() for s in st if s["from"] != "Система"]
    setters = sum(1 for s in msgs if re.match(r"(встановити|звʼязати|розірвати|set)", s["msg"]))
    return {"операцій": len([o for o in d.ops if o in D.OPS]), "порушень": len([f for f in findings if f[0] in ("К1", "П1", "Т1", "Е1", "З1")]),
            "сеттери": round(100 * setters / len(msgs), 1) if msgs else 0.0, "обовʼязків": metrics["обов’язків"],
            "контролери": metrics["частка обов’язків контролерів, %"], "контролерів": metrics["контролерів"]}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys_p, user = D.build("Б")
    user = user.replace(f"-- {D.EXAMPLE}", f"-- Зразок розподілу трьох операцій\n{sample()}")
    for t, s in ((0.0, 1), (0.7, 2), (0.7, 3)):
        name = f"Зр-t{t}-s{s}"
        f = D.RUNS / f"{name}.json"
        if not f.exists():
            msgs = [{"role": "system", "content": sys_p}, {"role": "user", "content": user}]
            text, pt, ot, sec = D.ollama(msgs, t, s)
            msgs.append({"role": "assistant", "content": text})
            f.write_text(json.dumps({"cond": "Зр", "messages": msgs, "history": [{"prompt_tokens": pt, "out_tokens": ot, "sec": sec}]},
                                    ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    book = json.loads((ROOT / "chapters/ch08/code/p83-uk/design_eval.json").read_text(encoding="utf-8"))
    rows = {n: {k: r[{"обовʼязків": "призначено обовʼязків", "контролери": "частка контролерів", "сеттери": "сеттери, %"}.get(k, k)]
                for k in ("операцій", "порушень", "сеттери", "обовʼязків", "контролери", "контролерів")}
            for r in book for n in [r["прогін"]] if n.startswith("В-")}
    rows.update({f"Зр-t{t}-s{s}": measure(f"Зр-t{t}-s{s}") for t, s in ((0.0, 1), (0.7, 2), (0.7, 3))})
    print(f"{'прогін':12} " + " ".join(f"{k:>12}" for k in rows["В-t0.0-s1"]))
    for n, r in rows.items():
        print(f"{n:12} " + " ".join(f"{v:>12}" for v in r.values()))
    for c in ("В-", "Зр-"):
        sel = [r for n, r in rows.items() if n.startswith(c)]
        print(f"середнє {c[:-1]:4} " + ", ".join(f"{k} {statistics.mean(r[k] for r in sel):.1f}" for k in sel[0]))


main()

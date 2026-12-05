"""FOR UKRAINIAN TEXT: recorded experiment on the Ukrainian model, prompts and answers.

Завдання 9.1-5. Приклад СВ-П1 зі знімком-запитанням на етапі моделі.

Умови: Пс+ — етап 1 із запитанням; етапи 2 і 3 отримують модель ІЗ ВІДПОВІДІ етапу 1 (а не прийняту аналітиком),
і запитання в них не повторюється; О+ — один запит із запитанням. Прогони: t=0 зерно 1; t=0,7 зерна 2, 3.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "chapters/ch09/code/p91-uk"))
import pipeline_demo as P  # noqa: E402

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
Q = ("\n\nУточнення аналітика (знімок-запитання). Питання: клієнт А використав промокод П; чи може клієнт Б "
     "використати П? Відповідь: так — обмеження «не більше одного разу» діє окремо для кожного клієнта.")


def ask(name, prompt, t, seed, n_out):
    f = RUNS / f"{name}.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))["answer"]
    ans, sec, ntok = P.ask(prompt, t, seed, n_out)
    f.write_text(json.dumps({"t": t, "seed": seed, "sec": sec, "prompt_tokens": ntok, "prompt": prompt, "answer": ans},
                            ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    return ans


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    for t, s in P.RUNSET:
        tag = f"t{t}-s{s}"
        a1 = ask(f"q-П1-{tag}", P.P1 + Q, t, s, 3000)
        model = P.blocks(a1)[0] if P.blocks(a1) else a1
        p2 = P.P2.replace(P.ACCEPTED_MODEL, model.strip())
        a2 = ask(f"q-П2-{tag}", p2, t, s, 3000)
        ocl = P.blocks(a2)[0] if P.blocks(a2) else a2
        p3 = P.P3.replace(P.ACCEPTED_MODEL, model.strip()).replace(P.ACCEPTED_OCL, ocl.strip())
        a3 = ask(f"q-П3-{tag}", p3, t, s, 3000)
        ao = ask(f"q-О-{tag}", P.PO + Q, t, s, 5000)
        for label, ans in (("етап 1", a1), ("етап 2", a2), ("етап 3", a3), ("О+", ao)):
            print(f"\n===== {tag} {label}\n" + "\n".join(P.blocks(ans) or [ans]))


main()

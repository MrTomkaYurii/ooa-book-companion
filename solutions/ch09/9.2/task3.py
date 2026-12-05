"""FOR UKRAINIAN TEXT: recorded experiment on the Ukrainian model, prompts and answers.

Завдання 9.2-3. Суддя J1 із вимогою спершу побудувати контрприклад (J1к). Ті самі унікальні дійсні кандидати."""
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "chapters/ch09/code/p92-uk"))
sys.path.insert(0, str(ROOT / "solutions/common"))
import eval_study as E  # noqa: E402
import llm  # noqa: E402

HERE = Path(__file__).resolve().parent
OLD = "Поясни одним-двома реченнями, потім дай вердикт."
NEW = ("СПЕРШУ спробуй побудувати контрприклад: конкретний знімок (обʼєкти, значення атрибутів, звʼязки), на якому "
       "правило і кандидат дають різні значення. Наведи його й обчисли обидва значення. Якщо такого знімка не існує, "
       "поясни чому. Лише потім дай вердикт.")


def main():
    got = []
    for r in E.unique_valid():
        prompt = E.judge_prompt(r["id"], r["ocl"], "J1")
        assert OLD in prompt
        name = f"j-{r['conf']}-{r['id']}"
        a = llm.ask(HERE, name, prompt.replace(OLD, NEW), seed=1, temperature=0.0, num_predict=1500,
                    num_ctx=8192, system=E.SYSJ)["content"]
        m = re.findall(r"ВЕРДИКТ:\s*(ТАК|НІ)", a.upper())
        got.append((r, m[-1] if m else "?"))
    n = len(got)
    pos = [v for r, v in got if r["ok"]]
    neg = [v for r, v in got if not r["ok"]]
    right = pos.count("ТАК") + neg.count("НІ")
    weak = [v for r, v in got if r["verdict"] == "слабше"]
    print(f"J1к: n={n}, точність {right / n:.2f}; хибне прийняття {neg.count('ТАК')}/{len(neg)}; "
          f"хибне відхилення {pos.count('НІ')}/{len(pos)}; прийнято слабших {weak.count('ТАК')}/{len(weak)}; "
          f"без вердикту {sum(v == '?' for _, v in got)}")
    book = json.loads((ROOT / "chapters/ch09/code/p92-uk/judge_eval.json").read_text(encoding="utf-8"))["J1_t0.0_s1"]
    print("J1 (книга):", {k: book[k] for k in ("n", "acc", "tp", "fp", "tn", "fn", "unk")})


sys.stdout.reconfigure(encoding="utf-8")
main()

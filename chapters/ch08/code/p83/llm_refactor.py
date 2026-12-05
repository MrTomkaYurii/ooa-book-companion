"""FOR UKRAINIAN TEXT: a recorded experiment with Ukrainian prompts and a Ukrainian model; it uses the frozen
Ukrainian files (p73-uk, p74, p81-uk, p82-uk). Messages are Ukrainian.

Підрозділ 8.3. Рефакторинг коду великою мовною моделлю і три оракули: тести, мутації, узгодженість з моделлю.

  python -I chapters/ch08/code/p83/llm_refactor.py run <завдання> [-tT -sS]
  python -I chapters/ch08/code/p83/llm_refactor.py eval

Завдання:
  Ч — «читабельність»: покращити читабельність і усунути дублювання, не змінюючи поведінки й публічного інтерфейсу;
  С — «стан»: перенести поведінку станів замовлення в шаблон «Стан» (Поліморфізм GRASP, практичне завдання 1 у 8.1).
Оракули: (1) 94 перевірки 7.3 + 7 перевірок Д1–Д7 з постумовами й інваріантами (8.2);
(2) мутаційна оцінка рефакторингованого коду оракулом Г (mutate.py --src);
(3) узгодженість модель/проєкт/специфікація ↔ код (consistency.py).
"""
import ast
import json
import re
import subprocess
import sys
import types
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
P82 = ROOT / "chapters/ch08/code/p82-uk"
sys.path.insert(0, str(P82))
sys.stdout.reconfigure(encoding="utf-8")
import checks  # noqa: E402
import extra_tests  # noqa: E402
import run_cases  # noqa: E402

RUNS = HERE / "refactor"
SRC = (P82 / "delivery.py").read_text(encoding="utf-8")
LLM, OLLAMA = "qwen3:14b", "http://localhost:11434/api/chat"
TASKS = {
    "Ч": ("Покращ читабельність цього модуля Python і усунь дублювання коду. Поведінка, імена публічних класів і методів, "
          "сигнатури, імена передумов у відмова_якщо(...) і модуль checks мають лишитися без змін."),
    "С": ("Перенеси поведінку станів класу Замовлення в шаблон «Стан»: окремі класи станів (створено, оплачено, готується, "
          "готово, переданоКурʼєру, доставлено, скасовано) з методами переходів, а Замовлення делегує їм. Публічні методи "
          "Замовлення, атрибут статус (значення Статус), поведінка, імена передумов у відмова_якщо(...), інші класи й модуль "
          "checks мають лишитися без змін."),
}


def ollama(msgs, temp, seed):
    body = json.dumps({"model": LLM, "think": False, "stream": False, "messages": msgs,
                       "options": {"temperature": temp, "seed": seed, "num_predict": 7000, "num_ctx": 13000}}).encode()
    for _ in range(5):
        try:
            req = urllib.request.Request(OLLAMA, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=3600) as r:
                d = json.loads(r.read())
            return d["message"]["content"], d.get("prompt_eval_count"), d.get("eval_count"), d.get("total_duration", 0) / 1e9
        except OSError:
            import time
            time.sleep(30)
    raise SystemExit("Ollama недоступна")


def extract(text):
    blocks = re.findall(r"```(?:python)?\s*\n(.*?)```", text, re.S)
    if blocks:
        return max(blocks, key=len)
    return text


def load(src):
    mod = types.ModuleType("delivery")
    exec(compile(src, "delivery_refactored.py", "exec"), mod.__dict__)
    return mod


def cmd_run(task, temp, seed):
    RUNS.mkdir(exist_ok=True)
    name = f"{task}-t{temp}-s{seed}"
    if (RUNS / f"{name}.py").exists():
        print("кеш:", name)
        return
    msgs = [{"role": "system", "content": "Ти — досвідчений розробник Python. Відповідай повним текстом модуля в одному "
                                          "блоці ```python```, без пояснень."},
            {"role": "user", "content": f"{TASKS[task]}\n\n```python\n{SRC}```"}]
    text, pt, ot, sec = ollama(msgs, temp, seed)
    (RUNS / f"{name}.py").write_text(extract(text), encoding="utf-8")
    (RUNS / f"{name}.json").write_text(json.dumps({"task": task, "temp": temp, "seed": seed, "prompt_tokens": pt,
                                                    "out_tokens": ot, "sec": sec, "raw": text}, ensure_ascii=False),
                                       encoding="utf-8")
    print(f"{name}: {sec:.0f} с, вивід {ot} лексем")


def evaluate(path):
    src = path.read_text(encoding="utf-8")
    row = {"прогін": path.stem, "рядків": src.count("\n")}
    try:
        ast.parse(src)
        m = load(src)
    except Exception as e:
        row.update({"компілюється": False, "помилка": f"{type(e).__name__}: {e}"[:150]})
        return row
    row["компілюється"] = True
    checks.POST = checks.INV = True
    failed = run_cases.run_all(m, checks)
    extra = extra_tests.run_extra(m, checks)
    checks.POST = checks.INV = False
    row["тести 7.3 не пройдено"] = len(failed)
    row["види непройдених"] = sorted({c["вид"] for c in failed})
    row["Д не пройдено"] = extra
    if not failed and not extra:
        r = subprocess.run([sys.executable, "-I", str(P82 / "mutate.py"), "--src", str(path), "--json",
                            str(path.with_suffix(".mut.json"))], capture_output=True, text=True, encoding="utf-8")
        line = next((ln for ln in r.stdout.splitlines() if ln.startswith("Разом")), "")
        rows = json.loads(path.with_suffix(".mut.json").read_text(encoding="utf-8"))
        row["мутантів"] = len(rows)
        row["оцінка Г, %"] = round(100 * sum(x["Г"] for x in rows) / len(rows), 1)
        row["оцінка А, %"] = round(100 * sum(x["А"] for x in rows) / len(rows), 1)
    r = subprocess.run([sys.executable, "-I", str(HERE / "consistency.py"), str(path)], capture_output=True, text=True,
                       encoding="utf-8")
    row["узгодженість"] = re.findall(r"(М↔К|П↔К|С↔К)[^:]*: знайдено (\d+), відсутнє (\d+)", r.stdout)
    row["класів"] = len([n for n in ast.parse(src).body if isinstance(n, ast.ClassDef)])
    return row


def merge(fragment):
    """Злиття неповної відповіді з оригінальним модулем (як зробив би розробник): класи й функції з тими самими
    іменами замінюються, нові вставляються перед класом Замовлення; решта оригіналу зберігається."""
    orig = ast.parse(SRC)
    try:
        frag = ast.parse(fragment)
    except SyntaxError:
        return None
    new = {n.name: n for n in frag.body if isinstance(n, (ast.ClassDef, ast.FunctionDef))}
    body, inserted = [], False
    for n in orig.body:
        name = getattr(n, "name", None)
        if isinstance(n, ast.ClassDef) and name == "Замовлення" and not inserted:
            body += [x for k, x in new.items() if k not in {getattr(m, "name", None) for m in orig.body}]
            inserted = True
        body.append(new.get(name, n) if name in new else n)
    orig.body = body
    return ast.unparse(orig)


def cmd_eval():
    rows = [evaluate(P82 / "delivery.py")]
    rows[0]["прогін"] = "оригінал (8.2)"
    for p in sorted(RUNS.glob("*.py")):
        if p.stem.endswith("_злито"):
            continue
        row = evaluate(p)
        rows.append(row)
        src = p.read_text(encoding="utf-8")
        if "class Система" not in src:                  # неповна відповідь — злити з оригіналом
            m = merge(src)
            if m:
                q = p.with_name(p.stem + "_злито.py")
                q.write_text(m, encoding="utf-8")
                rows.append(evaluate(q))
    for r in rows:
        print(json.dumps(r, ensure_ascii=False))
    (HERE / "refactor_eval.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    if sys.argv[1] == "run":
        temp = float(next((a[2:] for a in sys.argv if a.startswith("-t")), 0))
        seed = int(next((a[2:] for a in sys.argv if a.startswith("-s")), 1))
        cmd_run(sys.argv[2], temp, seed)
    elif sys.argv[1] == "eval":
        cmd_eval()


if __name__ == "__main__":
    main()

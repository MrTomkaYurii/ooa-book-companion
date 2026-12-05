"""FOR UKRAINIAN TEXT: recorded experiment on the Ukrainian model, prompts and answers.

Досліди з локальною LLM: 8.1-5, 8.3-2, 8.3-3, 8.3-4.

  python solutions/ch08/8.3/llm_ch8.py      (відповіді кешуються в runs/; без Ollama — лише оцінювання)

Запити, формат .grasp і витяг відповіді беруться з книжкового llm_design.py; книжкова тека runs/ лише
читається. Зерна й температури — як у книзі: (0; 1), (0,7; 2), (0,7; 3).
"""
import collections
import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P81, P82, P83 = (ROOT / f"chapters/ch08/code/{x}" for x in ("p81-uk", "p82-uk", "p83-uk"))
for p in (P81, P82, P83, ROOT / "tools"):
    sys.path.insert(0, str(p))
import checks  # noqa: E402
import consistency  # noqa: E402
import extra_tests  # noqa: E402
import llm_design as book  # noqa: E402
import llm_refactor  # noqa: E402
import run_cases  # noqa: E402

gc = book.gc
sys.stdout.reconfigure(encoding="utf-8")
RUNS = HERE / "runs"
SEEDS = ((0.0, 1), (0.7, 2), (0.7, 3))
THREE = ("оформитиЗамовлення", "скасуватиОператором", "підтвердитиДоставку")
V2 = (P81 / "design_v2_grasp.grasp").read_text(encoding="utf-8")


def chat(name, messages, temperature, seed, num_predict=4000, num_ctx=12288):
    path = RUNS / f"{name}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    body = json.dumps({"model": book.LLM, "think": False, "stream": False, "messages": messages,
                       "options": {"temperature": temperature, "seed": seed, "num_predict": num_predict,
                                   "num_ctx": num_ctx}}).encode()
    start = time.time()
    request = urllib.request.Request(book.OLLAMA, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=3600) as response:
        answer = json.load(response)
    record = {"model": book.LLM, "options": {"temperature": temperature, "seed": seed}, "messages": messages,
              "content": answer["message"]["content"], "done_reason": answer.get("done_reason"),
              "eval_count": answer.get("eval_count"), "seconds": round(time.time() - start, 1)}
    RUNS.mkdir(exist_ok=True)
    path.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(f"[llm] {name}: {record['eval_count']} токенів, {record['seconds']} с", flush=True)
    return record


def measure(text, name, only=None, skip=()):
    """Перевірка grasp_check і метрики книжкового cmd_eval; only / skip — обмеження переліку операцій."""
    path = RUNS / f"{name}.grasp"
    RUNS.mkdir(exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    design = gc.Design(path, lenient=True)
    wanted = [o for o in book.OPS if (only is None or o in only) and o not in skip]
    for op in list(design.ops):
        if op not in wanted:
            del design.ops[op]
    full = gc.CONTRACTS
    gc.CONTRACTS = [c for c in full if c.name in wanted]
    findings, metrics, _, _ = gc.check(design)
    needed = sum(len(gc.duties(c)) for c in gc.CONTRACTS)
    gc.CONTRACTS = full
    messages = [s for steps in design.ops.values() for s in steps if s["from"] != "Система"]
    setters = sum(bool(re.match(r"(встановити|звʼязати|розірвати|set)", s["msg"])) for s in messages)
    by = collections.Counter(f[0] for f in findings)
    return {"операцій": len(design.ops), "з": len(wanted), "нерозпізнано": len(design.bad), "findings": findings,
            "by": by, "обовʼязків": f"{metrics['обов’язків']}/{needed}", "контролерів": metrics["контролерів"],
            "частка контролерів": metrics["частка обов’язків контролерів, %"],
            "сеттери": round(100 * setters / len(messages), 1) if messages else 0.0}


def line(result):
    rules = " ".join(f"{r} {result['by'].get(r, 0)}" for r in ("К1", "П1", "Т1", "Е1", "З1"))
    return (f"оп {result['операцій']}/{result['з']}, нерозп {result['нерозпізнано']} | {rules} | разом "
            f"{sum(result['by'].values())} | обовʼязків {result['обовʼязків']}, контролерів {result['контролерів']} "
            f"(їх частка {result['частка контролерів']} %), сеттерів {result['сеттери']} %")


def operation_text(design_text, op):
    start = design_text.index(f"операція {op}\n")
    end = design_text.find("\nоперація ", start + 1)
    return design_text[start:len(design_text) if end < 0 else end].rstrip()


# ------------------------------------------------------------------ 8.1-5
def task_8_1_5():
    print("===== 8.1-5. Проєкт трьох операцій від LLM (умова «контракти», без правил GRASP)")
    system, user = book.build("Б")
    user = user.replace("-- Запиши взаємодії для всіх 13 операцій.",
                        "-- Запиши взаємодії лише для трьох операцій: " + ", ".join(THREE) + ".")
    for temperature, seed in SEEDS:
        name = f"design3-t{temperature}-s{seed}"
        record = chat(name, [{"role": "system", "content": system}, {"role": "user", "content": user}],
                      temperature, seed, num_predict=2500)
        result = measure(book.extract(record["content"]), name, only=THREE)
        print(f"   t={temperature}, s={seed}: {line(result)}")
        for rule, op, _, message in result["findings"][:6]:
            print(f"      [{rule}] {op}: {message[:150]}")


# ------------------------------------------------------------------ 8.3-2
def task_8_3_2():
    print("===== 8.3-2. Зразок трьох операцій із v2 замість правил GRASP")
    system, user = book.build("Б")
    classes = [x for x in V2.splitlines() if x.startswith("клас ")]
    sample = "\n".join(classes) + "\n\n" + "\n\n".join(operation_text(V2, op) for op in THREE)
    user = user.replace("-- " + book.EXAMPLE, "-- Зразок розподілу для трьох операцій:\n" + sample)
    assert sample in user
    rest = tuple(o for o in book.OPS if o not in THREE)
    for temperature, seed in SEEDS:
        name = f"sample-t{temperature}-s{seed}"
        record = chat(name, [{"role": "system", "content": system}, {"role": "user", "content": user}],
                      temperature, seed)
        text = book.extract(record["content"])
        print(f"   t={temperature}, s={seed} ({record['done_reason']}), усі 13:  {line(measure(text, name))}")
        print(f"      лише 10 операцій БЕЗ зразка: {line(measure(text, name + '.rest', only=rest))}")
    print("   для порівняння — книжкові прогони умови В на тих самих 10 операціях:")
    for temperature, seed in SEEDS:
        path = P83 / "runs" / f"В-t{temperature}-s{seed}.json"
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            text = book.extract(data["messages"][-1]["content"])
            print(f"      В t={temperature}, s={seed}: {line(measure(text, f'bookV-t{temperature}-s{seed}', only=rest))}")


# ------------------------------------------------------------------ 8.3-3
ADVICE = {
    "К1": "Контролер сам змінює обʼєкти предметної області. Причина: контролеру приписано дії замість делегування. "
          "Дія: контролер надсилає ОДНЕ предметне повідомлення кореню агрегату (напр. «скасувати()»), а зміну стану "
          "виконує той обʼєкт, чиї це дані.",
    "Е1": "Обовʼязок виконує не власник даних. Причина: повідомлення-сеттер надіслано не тому обʼєкту. "
          "Дія: перенеси обовʼязок «встановити X.а» чи «звʼязати X.р» у повідомлення, яке отримує сам X.",
    "Т1": "Обʼєкт створює той, хто його не містить і не записує. Дія: надсилай «create» від класу, що містить або "
          "записує новий обʼєкт (для позицій, платежів і доставки це Замовлення).",
    "З1": "Відправник не бачить отримувача. Причина: повідомлення йде в обхід агрегату. Дія: надсилай через "
          "Замовлення, яке має асоціацію, або передай обʼєкт параметром.",
    "П1": "Обовʼязок з ефекту контракту нікому не призначено. Дія: додай повідомлення, яке його виконує.",
}


def diagnosis(findings, design):
    groups = collections.defaultdict(list)
    for rule, op, _, message in findings:
        groups[rule].append(f"{op}: {message}")
    lines = ["Діагноз причин порушень у твоєму описі взаємодій:"]
    for rule, items in sorted(groups.items(), key=lambda x: -len(x[1])):
        lines.append(f"\n[{rule}, випадків {len(items)}] {ADVICE.get(rule, '')}\nПриклади: " + "; ".join(items[:3]))
    if any(re.match(r"(встановити|звʼязати|розірвати)", s["msg"]) for st in design.ops.values() for s in st):
        lines.append("\nЗагальна причина: повідомлення названо як сеттери («встановити…»). Називай повідомлення "
                     "наміром предметної області; обовʼязки лишай у квадратних дужках.")
    lines.append("\nПерепроєктуй, усунувши ПРИЧИНИ. Відповідь — повний опис усіх 13 операцій між <GRASP> і </GRASP>.")
    return "\n".join(lines)


def task_8_3_3():
    print("===== 8.3-3. Ремонт-діагноз замість переліку порушень (умова Г)")
    for path in sorted((P83 / "runs").glob("Г-*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        temperature, seed = data["temp"], data["seed"]
        first = data["messages"][:3]                      # система, запит, перша відповідь книжкового прогону
        before_text = book.extract(first[2]["content"])
        name = f"diag-t{temperature}-s{seed}"
        before = measure(before_text, name + ".before")
        full = gc.Design(RUNS / f"{name}.before.grasp", lenient=True)
        record = chat(name, first + [{"role": "user", "content": diagnosis(before["findings"], full)}],
                      temperature, seed)
        print(f"   t={temperature}, s={seed}: перша відповідь (спільна):  {line(before)}")
        print(f"      після ДІАГНОЗУ ({record['done_reason']}):      "
              f"{line(measure(book.extract(record['content']), name))}")
        if len(data["messages"]) >= 5:
            listed = book.extract(data["messages"][-1]["content"])
            print(f"      книжка: після ПЕРЕЛІКУ порушень:  {line(measure(listed, name + '.list'))}")


# ------------------------------------------------------------------ 8.3-4
def apply_patch(source, patch_text):
    folder = Path(tempfile.mkdtemp())
    (folder / "delivery.py").write_text(source, encoding="utf-8", newline="\n")
    body = re.sub(r"(?m)^--- .*$", "--- a/delivery.py", patch_text)
    body = re.sub(r"(?m)^\+\+\+ .*$", "+++ b/delivery.py", body)
    if "--- a/delivery.py" not in body:
        body = "--- a/delivery.py\n+++ b/delivery.py\n" + body
    (folder / "p.diff").write_text(body.rstrip("\n") + "\n", encoding="utf-8", newline="\n")
    r = subprocess.run(["git", "apply", "--recount", "--ignore-whitespace", "p.diff"], cwd=folder, capture_output=True,
                       encoding="utf-8")
    return ((folder / "delivery.py").read_text(encoding="utf-8"), "") if r.returncode == 0 else (None, r.stderr.strip())


def task_8_3_4():
    print("===== 8.3-4. Рефакторинг «Стан» у формі латки")
    task = (llm_refactor.TASKS["С"] + " Відповідь — ЛИШЕ латка у форматі unified diff для файла delivery.py "
            "в одному блоці ```diff```: рядки --- і +++, блоки @@, незмінені рядки контексту дослівно. "
            "Не повторюй увесь модуль.")
    messages = [{"role": "system", "content": "Ти — досвідчений розробник Python."},
                {"role": "user", "content": f"{task}\n\n```python\n{llm_refactor.SRC}```"}]
    for temperature, seed in SEEDS[:2]:
        name = f"patch-t{temperature}-s{seed}"
        record = chat(name, messages, temperature, seed, num_predict=6000, num_ctx=16384)
        blocks = re.findall(r"```(?:diff|patch)?\s*\n(.*?)```", record["content"], re.S)
        patch = max(blocks, key=len) if blocks else record["content"]
        (RUNS / f"{name}.diff").write_text(patch, encoding="utf-8", newline="\n")
        hunks = len(re.findall(r"(?m)^@@", patch))
        added = len(re.findall(r"(?m)^\+(?!\+\+)", patch))
        removed = len(re.findall(r"(?m)^-(?!--)", patch))
        print(f"   t={temperature}, s={seed} ({record['eval_count']} токенів, {record['done_reason']}): "
              f"блоків @@ {hunks}, додано {added}, вилучено {removed}")
        result, error = apply_patch(llm_refactor.SRC, patch)
        if result is None:
            print(f"      латка НЕ ЗАСТОСОВУЄТЬСЯ: {error.splitlines()[0][:200] if error else '?'}")
            continue
        (RUNS / f"{name}.py").write_text(result, encoding="utf-8", newline="\n")
        try:
            module = llm_refactor.load(result)
        except Exception as e:
            print(f"      застосовано, але модуль не завантажується: {type(e).__name__}: {e}")
            continue
        checks.POST = checks.INV = True
        failed = run_cases.run_all(module, checks)
        extra = extra_tests.run_extra(module, checks)
        checks.POST = checks.INV = False
        print(f"      тести: з 94 не пройдено {len(failed)}, з 7 — {len(extra)} {extra}")
        consistency.report(RUNS / f"{name}.py")


if __name__ == "__main__":
    chosen = sys.argv[1:] or ["8.1-5", "8.3-2", "8.3-3", "8.3-4"]
    for key, function in (("8.1-5", task_8_1_5), ("8.3-2", task_8_3_2), ("8.3-3", task_8_3_3),
                          ("8.3-4", task_8_3_4)):
        if key in chosen:
            function()

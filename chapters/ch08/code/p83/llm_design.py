"""FOR UKRAINIAN TEXT: a recorded experiment with Ukrainian prompts and a Ukrainian model; it uses the frozen
Ukrainian files (p73-uk, p74, p81-uk, p82-uk). Messages are Ukrainian.

Підрозділ 8.3. Розподіл обов’язків великою мовною моделлю і його перевірка засобом grasp_check.py (8.1).

  python -I chapters/ch08/code/p83/llm_design.py run <умова> [-tT -sS]   — запит до qwen3:14b (Ollama), кеш у runs/
  python -I chapters/ch08/code/p83/llm_design.py eval                      — перевірка всіх прогонів

Умови (кожна містить модель класів, перелік 13 системних операцій, формат .grasp і один приклад операції):
  А  — «вимоги»: лише назви операцій з прецедентами й акторами (без ефектів контрактів);
  Б  — «контракти»: + ефекти й передумови контрактів (contracts_v6.ct);
  В  — «контракти + GRASP»: + правила К1, Т1, Е1, З1 і вказівка на корінь агрегату;
  Г  — В + до двох ітерацій ремонту за звітом grasp_check.py.
"""
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "chapters/ch08/code/p81-uk"))
sys.path.insert(0, str(ROOT / "chapters/ch07/code/p74"))
sys.stdout.reconfigure(encoding="utf-8")
import grasp_check as gc  # noqa: E402
from ocl_llm import model_text  # noqa: E402

RUNS = HERE / "runs"
CT = (ROOT / "chapters/ch07/code/p73-uk/contracts_v6.ct").read_text(encoding="utf-8")
LLM, OLLAMA = "qwen3:14b", "http://localhost:11434/api/chat"

FORMAT = """Формат відповіді — текстовий опис проєктних взаємодій (.grasp), без пояснень, між тегами <GRASP> і </GRASP>:
  клас <Імʼя> «control»|«fabrication»|«repository»|«adapter»      — оголошення класів, яких немає в моделі
  операція <системнаОперація>
    <Відправник> -> <Отримувач> : <повідомлення>(аргументи) [обовʼязок; обовʼязок]
Перше повідомлення кожної операції надсилає «Система». Обовʼязки в квадратних дужках — що виконує повідомлення:
«створити X» (виконує відправник повідомлення «create»), «встановити X.атрибут», «звʼязати X.роль», «розірвати X.роль»,
«знати X.означення» (виконує отримувач). Кілька однакових обовʼязків: «встановити X.а, X.б»."""
EXAMPLE = """Приклад для однієї операції:
клас КонтролерКухні «control»
операція прийнятиЗамовлення
  Система -> КонтролерКухні : прийнятиЗамовлення(замовлення)
  КонтролерКухні -> Замовлення : прийняти() [встановити Замовлення.статус]"""
RULES = """Правила розподілу обовʼязків (GRASP):
К1 Контролер: системну подію отримує клас «control» (один на прецедент або групу споріднених операцій); контролер сам
   не змінює атрибутів і звʼязків обʼєктів предметної області, а делегує.
Т1 Творець: обʼєкт X створює клас, що містить X (композиція) або записує X (асоціація); не контролер.
Е1 Експерт: атрибут встановлює, звʼязок створює і означення обчислює сам власник даних (клас X).
З1 Видимість: відправник надсилає повідомлення лише обʼєктам, з якими має асоціацію, отриманим як параметр,
   створеним ним або штучним класам; не ланцюжком навігації.
Замовлення — корінь агрегату: зміни позицій, доставки й платежів ідуть через Замовлення.
Час, номери, зберігання і платіжний провайдер — штучні класи («fabrication», «repository», «adapter»)."""
OPS = [c.name for c in gc.CONTRACTS]


def op_list():
    out = []
    for c in gc.CONTRACTS:
        out.append(f"- {c.name}({', '.join(n + ' : ' + t for n, t in c.params)}) — {c.uc}; актор: {c.actor}")
    return "\n".join(out)


def contracts_compact():
    """Контракти без службових рядків: заголовок, pre, ефект."""
    keep = []
    for ln in CT.splitlines():
        s = ln.strip()
        if s.startswith(("операція", "pre ", "ефект:")) or (ln.startswith("    ") and not s.startswith("post")):
            keep.append(ln)
    return "\n".join(keep)


def build(cond):
    sys_p = ("Ти — проєктувальник обʼєктно-орієнтованих систем. За моделлю предметної області запиши проєктні взаємодії "
             "системних операцій: хто отримує подію, кому делегує і хто виконує кожен обовʼязок. " + FORMAT)
    user = f"-- Модель класів (PlantUML)\n{model_text()}\n-- Системні операції (13)\n{op_list()}\n"
    if cond in ("Б", "В", "Г"):
        user += f"-- Контракти операцій (передумови й ефект)\n{contracts_compact()}\n"
    if cond in ("В", "Г"):
        user += f"-- {RULES}\n"
    user += f"-- {EXAMPLE}\n-- Запиши взаємодії для всіх 13 операцій."
    return sys_p, user


def ollama(msgs, temp, seed):
    body = json.dumps({"model": LLM, "think": False, "stream": False, "messages": msgs,
                       "options": {"temperature": temp, "seed": seed, "num_predict": 4000, "num_ctx": 12288}}).encode()
    for attempt in range(5):
        try:
            req = urllib.request.Request(OLLAMA, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=1800) as r:
                d = json.loads(r.read())
            return d["message"]["content"], d.get("prompt_eval_count"), d.get("eval_count"), d.get("total_duration", 0) / 1e9
        except OSError:
            import time
            time.sleep(30)
    raise SystemExit("Ollama недоступна")


def extract(text):
    m = re.search(r"<GRASP>(.*?)(?:</GRASP>|$)", text, re.S)
    s = m.group(1) if m else text
    s = re.sub(r"```\w*", "", s)
    return s.strip() + "\n"


def check_text(text, name):
    p = RUNS / f"{name}.grasp"
    p.write_text(text, encoding="utf-8")
    d = gc.Design(p, lenient=True)
    findings, metrics, owner, stats = gc.check(d)
    return d, findings, metrics


def feedback(d, findings):
    lines = [f"[{r}] {op}: {msg}" for r, op, _, msg in findings[:40]]
    lines += [f"нерозпізнаний рядок {i}: «{s}»" for i, s in d.bad[:10]]
    return ("Засіб перевірки знайшов порушення:\n" + "\n".join(lines) +
            "\nВиправ опис взаємодій. Відповідь — повний опис усіх 13 операцій між <GRASP> і </GRASP>.")


def cmd_run(cond, temp, seed):
    RUNS.mkdir(exist_ok=True)
    name = f"{cond}-t{temp}-s{seed}"
    if (RUNS / f"{name}.json").exists():
        print("кеш:", name)
        return
    base = "В" if cond == "Г" else cond
    sys_p, user = build(base)
    msgs = [{"role": "system", "content": sys_p}, {"role": "user", "content": user}]
    hist = []
    text, pt, ot, sec = ollama(msgs, temp, seed)
    msgs.append({"role": "assistant", "content": text})
    hist.append({"prompt_tokens": pt, "out_tokens": ot, "sec": sec})
    rounds = 1 if cond == "Г" else 0
    for r in range(rounds):
        d, f, _ = check_text(extract(text), name)
        if not f and not d.bad:
            break
        msgs.append({"role": "user", "content": feedback(d, f)})
        text, pt, ot, sec = ollama(msgs, temp, seed)
        msgs.append({"role": "assistant", "content": text})
        hist.append({"prompt_tokens": pt, "out_tokens": ot, "sec": sec})
    (RUNS / f"{name}.json").write_text(json.dumps({"cond": cond, "temp": temp, "seed": seed, "messages": msgs,
                                                    "history": hist}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{name}: раундів {len(hist)}, {sum(h['sec'] for h in hist):.0f} с, лексем запиту {hist[0]['prompt_tokens']}")


def cmd_eval():
    rows = []
    for p in sorted(RUNS.glob("*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        text = extract(r["messages"][-1]["content"])
        d, findings, metrics = check_text(text, p.stem)
        by = {k: sum(1 for f in findings if f[0] == k) for k in ("К1", "П1", "Т1", "Е1", "З1")}
        ops = len([o for o in d.ops if o in OPS])
        cmap = {c.name: c for c in gc.CONTRACTS}
        extra = 0                                   # обовʼязки, яких немає в ефекті контракту (вигадані зміни стану)
        for op, st in d.ops.items():
            need = gc.duties(cmap[op]) if op in cmap else []
            for s_ in st:
                for du in s_["duties"]:
                    if du[2] == "*" or any(gc.matches(n, [du]) for n in need):
                        continue
                    extra += 1
        model_cls = set(gc.DOM["classes"])
        invented = sorted({x for st in d.ops.values() for s in st for x in (s["from"], s["to"])}
                          - model_cls - set(d.kinds) - {"Система"})
        msgs = [s_ for st in d.ops.values() for s_ in st if s_["from"] != "Система"]
        setters = sum(1 for s_ in msgs if re.match(r"(встановити|звʼязати|розірвати|set)", s_["msg"]))
        setter_pct = round(100 * setters / len(msgs), 1) if msgs else 0
        row = {"прогін": p.stem, "сеттери, %": setter_pct, "умова": r["cond"], "операцій": ops, "нерозпізнано": len(d.bad), **by,
               "порушень": sum(by.values()), "вигадані обовʼязки": extra, "призначено обовʼязків": metrics["обов’язків"],
               "частка контролерів": metrics["частка обов’язків контролерів, %"],
               "контролерів": metrics["контролерів"], "пар залежностей": metrics["пар залежностей"],
               "вигадані класи": invented, "раундів": len(r["history"]),
               "лексем запиту": r["history"][0]["prompt_tokens"], "с": round(sum(h["sec"] for h in r["history"]))}
        rows.append(row)
        print(f"{p.stem:12} оп {ops:2}/13 нерозп {len(d.bad):2} К1 {by['К1']:2} П1 {by['П1']:2} Т1 {by['Т1']:2} "
              f"Е1 {by['Е1']:2} З1 {by['З1']:2} | обовʼязків {metrics['обов’язків']:2}/51, контролери "
              f"{metrics['частка обов’язків контролерів, %']:5.1f} %, контролерів {metrics['контролерів']}, "
              f"зайвих обовʼязків {extra}, сеттерів {setter_pct} %, класи поза моделлю {invented}")
    (HERE / "design_eval.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    if sys.argv[1] == "run":
        cond = sys.argv[2]
        temp = float(next((a[2:] for a in sys.argv if a.startswith("-t")), 0))
        seed = int(next((a[2:] for a in sys.argv if a.startswith("-s")), 1))
        cmd_run(cond, temp, seed)
    elif sys.argv[1] == "eval":
        cmd_eval()


if __name__ == "__main__":
    main()

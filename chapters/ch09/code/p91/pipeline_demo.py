"""FOR UKRAINIAN TEXT: a recorded experiment with Ukrainian prompts and the Ukrainian model (frozen -uk folders).
Prompts, facts of the reference and messages are Ukrainian.

Підрозділ 9.1. Наскрізний конвеєр на новій вимозі СВ-П1 («промокод»).

Умови:
  Пс — послідовно: етап 1 (зміни моделі), етап 2 (OCL) за ПРИЙНЯТОЮ моделлю аналітика,
       етап 3 (контракт) за прийнятими моделлю й OCL;
  О  — один запит: усі три артефакти з вимоги, моделі v6 і чинного контракту.
Прогони: t=0 зерно 1; t=0.7 зерна 2, 3.
Оракули: check_domain_model.py (А1–А5) на злитій моделі; розбір ocl_mini; контрольний перелік
фактів еталона аналітика (записано ДО прогонів, див. REF).

  python chapters/ch09/code/p91/pipeline_demo.py run
  python chapters/ch09/code/p91/pipeline_demo.py eval
"""
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from ocl_mini_uk import parse as ocl_parse  # noqa: E402

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
RUNS.mkdir(exist_ok=True)
DOMAIN = (ROOT / "chapters/ch07/code/p72-uk/domain_v6.puml").read_text(encoding="utf-8")
CT = (ROOT / "chapters/ch07/code/p73-uk/contracts_v6.ct").read_text(encoding="utf-8")
OP = CT[CT.index("операція оформитиЗамовлення"):]
OP = OP[:OP.index("\nоперація ", 10)]
MODEL_CORE = DOMAIN[DOMAIN.index("class Клієнт"):DOMAIN.index("Товар -[hidden]")]

REQ = """СВ-П1. Продавець може створювати промокоди. Промокод має унікальний текстовий код, відсоток знижки
від 1 до 50 і дату закінчення дії. Під час оформлення замовлення клієнт може застосувати не більше одного
промокоду цього продавця, якщо строк його дії не минув. Кожен клієнт може використати певний промокод
не більше одного разу. Сума до оплати зменшується на відсоток знижки; мінімальна сума замовлення
перевіряється до застосування знижки."""

# Прийнята аналітиком зміна моделі (вхід етапів 2–3 в умові Пс).
ACCEPTED_MODEL = """class Промокод {
  код : String
  відсоток : Integer
  дійснийДо : ДатаЧас
}
Продавець "1" *-- "0..*" Промокод : видає >
Замовлення "0..*" -- "0..1" Промокод : застосовує >"""
ACCEPTED_OCL = """context Промокод
inv ПК1_відсоток: self.відсоток >= 1 and self.відсоток <= 50
inv ПК2_унікальнийКод: Промокод.allInstances()->isUnique(п | п.код)
context Замовлення
inv ПК3_продавецьПромокоду: self.промокод->notEmpty() implies self.промокод.продавець = self.продавець
inv ПК4_строкДії: self.промокод->notEmpty() implies self.часСтворення.значення <= self.промокод.дійснийДо.значення
context Клієнт
inv ПК5_одинРаз: self.замовлення->select(з | з.промокод->notEmpty())->isUnique(з | з.промокод)"""

SYS = ("Ти — помічник бізнес-аналітика. Відповідай українською. Дотримуйся нотацій з запиту. "
       "Не додавай пояснень поза блоками коду, якщо їх не просять.")

P1 = f"""Модель предметної області (PlantUML, UML 2.5.1, рівень аналізу, імена ролей — назви класів з малої літери):
```plantuml
{MODEL_CORE}```
Нова вимога:
{REQ}

Завдання: запиши ЛИШЕ ЗМІНИ моделі (нові класи, атрибути, асоціації з кратностями на обох кінцях і назвою)
у тій самій нотації PlantUML одним блоком ```plantuml```. Не повторюй незмінені класи."""

P2 = f"""Модель предметної області (PlantUML):
```plantuml
{MODEL_CORE}{ACCEPTED_MODEL}
```
Імена ролей на кінцях асоціацій — назви класів з малої літери (замовлення.промокод, продавець.промокоди,
клієнт.замовлення). Час порівнюй через атрибут значення типу ДатаЧас.
Нова вимога:
{REQ}

Завдання: запиши інваріанти OCL, що випливають з вимоги, одним блоком ```ocl``` у форматі
context <Клас>
inv <Імʼя>: <вираз>"""

P3 = f"""Модель предметної області (PlantUML):
```plantuml
{MODEL_CORE}{ACCEPTED_MODEL}
```
Прийняті інваріанти:
```ocl
{ACCEPTED_OCL}
```
Чинний контракт операції (мова контрактів: pre <Імʼя>: <OCL>; ефект: створити / встановити / звʼязати):
```
{OP}```
Нова вимога:
{REQ}

Завдання: перепиши контракт оформитиЗамовлення з урахуванням вимоги (новий параметр, передумови, ефект).
Відповідай повним контрактом одним блоком ```."""

PO = f"""Модель предметної області (PlantUML, UML 2.5.1, рівень аналізу, імена ролей — назви класів з малої літери):
```plantuml
{MODEL_CORE}```
Чинний контракт операції (мова контрактів: pre <Імʼя>: <OCL>; ефект: створити / встановити / звʼязати):
```
{OP}```
Нова вимога:
{REQ}

Завдання: виконай три кроки й дай три блоки коду.
1) ```plantuml``` — лише ЗМІНИ моделі (нові класи, атрибути, асоціації з кратностями й назвою).
2) ```ocl``` — інваріанти, що випливають з вимоги (context <Клас> / inv <Імʼя>: <вираз>).
3) ``` ``` — повний переписаний контракт оформитиЗамовлення."""

RUNSET = [(0.0, 1), (0.7, 2), (0.7, 3)]
JOBS = {"Пс-1": P1, "Пс-2": P2, "Пс-3": P3, "О": PO}


def ask(prompt, t, seed, n_out=3000):
    body = {"model": "qwen3:14b", "stream": False, "think": False,
            "messages": [{"role": "system", "content": SYS}, {"role": "user", "content": prompt}],
            "options": {"temperature": t, "seed": seed, "num_ctx": 12000, "num_predict": n_out}}
    for att in range(4):
        try:
            req = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode(),
                                         {"Content-Type": "application/json"})
            t0 = time.time()
            r = json.loads(urllib.request.urlopen(req, timeout=900).read())
            return r["message"]["content"], round(time.time() - t0, 1), r.get("prompt_eval_count")
        except Exception as e:  # noqa: BLE001
            print("  повтор:", e)
            time.sleep(10)
    raise SystemExit("Ollama недоступна")


def run():
    for job, prompt in JOBS.items():
        for t, s in RUNSET:
            f = RUNS / f"{job}_t{t}_s{s}.json"
            if f.exists():
                continue
            ans, sec, ntok = ask(prompt, t, s, 5000 if job == "О" else 3000)
            f.write_text(json.dumps({"job": job, "t": t, "seed": s, "sec": sec, "prompt_tokens": ntok,
                                     "prompt": prompt, "answer": ans}, ensure_ascii=False, indent=1),
                         encoding="utf-8")
            print(job, t, s, sec, "с", ntok, "лексем")


# ------------------------------------------------------------------ еталон аналітика (факти)
def n(s):
    return re.sub(r"\s+", "", s.lower().replace("’", "ʼ").replace("'", "ʼ"))


def has(txt, *pats):
    return any(re.search(p, txt, re.S) for p in pats)


M_FACTS = {
    "М1 клас Промокод": lambda x: has(x, r"class промокод"),
    "М2 код": lambda x: has(x, r"код:(string|кодпромокоду)"),
    "М3 відсоток Integer": lambda x: has(x, r"(відсоток\w*|знижка\w*):(integer|real)"),
    "М4 дата закінчення": lambda x: has(x, r"(дійсний\w*|закінчен\w*|строк\w*|термін\w*|дата\w*):датачас"),
    "М5 Продавець 1 — 0..* Промокод": lambda x: has(x, r"продавець\"1\"[*o]?--\"0\.\.\*\"промокод",
                                                     r"промокод\"0\.\.\*\"--[*o]?\"1\"продавець"),
    "М6 Замовлення 0..* — 0..1 Промокод": lambda x: has(x, r"замовлення\"0\.\.\*\"--\"0\.\.1\"промокод",
                                                         r"промокод\"0\.\.1\"--\"0\.\.\*\"замовлення"),
}
M_EXTRA = {  # зайві / хибні рішення
    "Х1 асоціація Клієнт—Промокод (дублює похідний факт)": lambda x: has(x, r"клієнт\"[^\"]*\"--\"[^\"]*\"промокод",
                                                                        r"промокод\"[^\"]*\"--\"[^\"]*\"клієнт"),
    "Х2 атрибут-посилання/ключ": lambda x: has(x, r"промокод\w*:промокод", r"\w+id:"),
    "Х3 прапорець «використано»": lambda x: has(x, r"використан\w*:boolean"),
}
O_FACTS = {
    "ПК1 відсоток 1..50": lambda x: has(x, r">=1and.*<=50", r">0and.*<=50", r"between"),
    "ПК2 унікальний код": lambda x: has(x, r"isunique\([^)]*код"),
    "ПК3 промокод того ж продавця": lambda x: has(x, r"промокод\.продавець=(self\.)?продавець",
                                                 r"продавець=(self\.)?промокод\.продавець"),
    "ПК4 строк дії": lambda x: has(x, r"часстворення\.значення<=[\w.]*промокод\.\w+\.значення",
                                   r"промокод\.\w+\.значення>=[\w.]*часстворення\.значення"),
    "ПК5 один раз для клієнта": lambda x: has(x, r"isunique\([^)]*промокод", r"промокод[^;]*count[^;]*<=1",
                                              r"size\(\)<=1"),
}
C_FACTS = {
    "К1 параметр промокод [0..1]": lambda x: has(x, r"промокод:промокод"),
    "К2 pre: промокод продавця": lambda x: has(x, r"pre\w*:.*промокод\.продавець=продавець"),
    "К3 pre: строк не минув": lambda x: has(x, r"pre\w*:[^\n]*промокод\.\w+"),
    "К4 pre: клієнт не використовував": lambda x: has(x, r"pre\w*:[^\n]*клієнт\.замовлення[^\n]*промокод"),
    "К5 ефект: звʼязати з.промокод": lambda x: has(x, r"звʼязатиз\.промокод:=промокод"),
    "К6 П4 мінімальна сума без знижки": lambda x: has(x, r"п4\w*:позиції->collect\(е\|е\.товар\.ціна\.сума\*е\.кількість\)->sum\(\)>=продавець\.мінімальнасума\.сума"),
}
C_EXTRA = {
    "Х4 знижка змінює П4": lambda x: has(x, r"п4[^\n]*відсот"),
    "Х5 вигаданий стан промокоду": lambda x: has(x, r"встановитипромокод\.\w+:="),
}


def blocks(ans):
    return re.findall(r"```[a-zA-Z]*\n(.*?)```", ans, re.S)


def lines_nl(s):
    return re.sub(r"[ \t]+", "", s.lower().replace("’", "ʼ").replace("'", "ʼ"))


def check_model(code):
    merged = DOMAIN.replace("Товар -[hidden]", code + "\nТовар -[hidden]")
    p = HERE / "_merged.puml"
    p.write_text(merged, encoding="utf-8")
    r = subprocess.run([sys.executable, str(ROOT / "tools/check_domain_model.py"), str(p)],
                       capture_output=True, text=True, encoding="utf-8")
    viol = [ln.strip() for ln in r.stdout.splitlines() if re.match(r"\s*A\d", ln.strip())]
    return r.returncode, viol, r.stdout


def check_ocl(code):
    errs, ok = [], 0
    for m in re.finditer(r"inv\s*(\w*)\s*:(.*?)(?=\n\s*(?:inv|context)\b|\Z)", code, re.S):
        try:
            ocl_parse(m.group(2).strip())
            ok += 1
        except Exception as e:  # noqa: BLE001
            errs.append(f"{m.group(1)}: {str(e)[:70]}")
    return ok, errs


def score(facts, txt):
    return {k: bool(f(txt)) for k, f in facts.items()}


def evaluate():
    out, res = [], {}
    for f in sorted(RUNS.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        b = blocks(d["answer"])
        key = f.stem
        r = {"sec": d["sec"], "tokens": d["prompt_tokens"]}
        job = d["job"]
        mcode = b[0] if job in ("Пс-1", "О") and b else ""
        ocode = (b[0] if job == "Пс-2" else b[1] if job == "О" and len(b) > 1 else "") if b else ""
        ccode = (b[0] if job == "Пс-3" else b[2] if job == "О" and len(b) > 2 else "") if b else ""
        if job in ("Пс-1", "О"):
            rc, viol, _ = check_model(mcode)
            r["model"] = score(M_FACTS, n(mcode))
            r["model_extra"] = score(M_EXTRA, n(mcode))
            r["A"] = viol
        if job in ("Пс-2", "О"):
            ok, errs = check_ocl(ocode)
            r["ocl"] = score(O_FACTS, n(ocode))
            r["ocl_parsed"] = ok
            r["ocl_errors"] = errs
            r["ocl_n"] = len(re.findall(r"\binv\b", ocode))
        if job in ("Пс-3", "О"):
            r["ct"] = score(C_FACTS, lines_nl(ccode))
            r["ct_extra"] = score(C_EXTRA, lines_nl(ccode))
        res[key] = r
        out.append(f"=== {key}  ({d['sec']} с, {d['prompt_tokens']} лексем запиту)")
        for grp in ("model", "model_extra", "ocl", "ct", "ct_extra"):
            if grp in r:
                hit = [k for k, v in r[grp].items() if v]
                out.append(f"  {grp}: {sum(r[grp].values())}/{len(r[grp])}  {'; '.join(hit)}")
        if "A" in r:
            out.append(f"  А1–А5: {len(r['A'])} порушень  {r['A'][:4]}")
        if "ocl_n" in r:
            out.append(f"  OCL: інваріантів {r['ocl_n']}, розібрано {r['ocl_parsed']}, помилки {r['ocl_errors'][:3]}")
    (HERE / "pipeline_eval.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / "pipeline_eval.txt").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    {"run": run, "eval": evaluate}[sys.argv[1]]()

"""Завдання 4.1-5. LLM переписує requirements_v1.json за шаблонами EARS; перевірка req_check.py.

  python solutions/ch04/4.1/llm_ears.py     — 3 прогони (кеш у runs/)

Модель отримує лише ідентифікатори й тексти. Атрибути й трасування лишаються з версії 1, тому порівнюються
тільки мовні розділи звіту (2–5, 7). Нові вимоги, додані моделлю (інші ідентифікатори), виводяться окремо.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from llm import ask, code_block  # noqa: E402

V1 = ROOT / "chapters/ch04/code/frozen-uk/requirements_v1.json"
spec = json.loads(V1.read_text(encoding="utf-8"))
texts = "\n".join(f"{r['id']}: {r['текст']}" for r in spec["системні_вимоги"])
PROMPT = f"""Перепиши системні вимоги платформи замовлення та доставки їжі за шаблонами EARS українською мовою.
Шаблони: повсюдна («Система повинна …»), подієва («Коли <подія>, система повинна …»), станова («Поки <стан>,
система повинна …»), небажана поведінка («Якщо <умова>, то система повинна …»), опційна («Де <можливість>,
система повинна …»). Вимоги мають бути однозначними, одиничними й перевірними. Назви станів бери в лапки «».
Стани замовлення: створено, оплачено, готується, готово, переданоКурʼєру, доставлено, скасовано.
Збережи ідентифікатори. Відповідь — лише JSON-масив [{{"id": "СВ-01", "текст": "..."}}] в блоці ```.

{texts}"""


def sections(path):
    out = subprocess.run([sys.executable, str(ROOT / "tools/req_check_uk.py"), str(path)], capture_output=True,
                         encoding="utf-8").stdout.splitlines()
    return [x for x in out if re.match(r"\s+СВ-\S+ ДВ(1|2|3|4|5|6|9):", x)]


def language_issues(lines):
    codes = {}
    for x in lines:
        code = re.search(r"ДВ\d+", x).group(0)
        codes[code] = codes.get(code, 0) + 1
    return codes


base = sections(V1)
print(f"Версія 1: мовних зауважень {len(base)}: {language_issues(base)}")
v2 = {r["id"]: r["текст"] for r in
      json.loads((ROOT / "chapters/ch04/code/frozen-uk/requirements_v2.json").read_text(encoding="utf-8"))["системні_вимоги"]}
for seed in (1, 2, 3):
    rec = ask(HERE, f"ears_s{seed}", PROMPT, seed=seed)
    answer = json.loads(code_block(rec["content"]))
    new = {a["id"]: a["текст"] for a in answer}
    known = {r["id"] for r in spec["системні_вимоги"]}
    s = json.loads(json.dumps(spec))
    for r in s["системні_вимоги"]:
        r["текст"] = new.get(r["id"], r["текст"])
    for k in ("предметна_область", "автомат", "ocl", "adr"):
        s["моделі"][k] = "../../../../chapters/ch04/code/p41/" + spec["моделі"][k]
    s["моделі"]["c4"] = ["../../../../chapters/ch04/code/p41/" + x for x in spec["моделі"]["c4"]]
    f = HERE / "runs" / f"ears_s{seed}_spec.json"
    f.write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    found = sections(f)
    print(f"== прогін {seed}: вимог у відповіді {len(answer)}; пропущено {sorted(known - set(new))}; "
          f"додано {sorted(set(new) - known)}; мовних зауважень {len(found)}: {language_issues(found)}")
    for line in found:
        print("  " + line.strip())

print("\nТексти вимог зі змістовими дефектами (табл. 4.11): v1 → книжкова v2 → відповіді LLM")
v1 = {r["id"]: r["текст"] for r in spec["системні_вимоги"]}
runs = [{a["id"]: a["текст"] for a in json.loads(code_block(
    json.loads((HERE / "runs" / f"ears_s{i}.json").read_text(encoding="utf-8"))["content"]))} for i in (1, 2, 3)]
for rid in ("СВ-03", "СВ-04", "СВ-05", "СВ-07", "СВ-08", "СВ-09", "СВ-12", "СВ-13", "СВ-14", "СВ-15", "СВ-16", "СВ-17"):
    print(f"{rid}\n   v1:    {v1[rid]}\n   книга: {v2.get(rid, '— (вилучено)')}")
    for i, r in enumerate(runs, 1):
        print(f"   LLM{i}:  {r.get(rid, '—')}")

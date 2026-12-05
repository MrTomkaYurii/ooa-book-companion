"""Завдання 1.4-5. Прогони за protocol.md: режим А (одразу код) і Б (чотири кроки), по 3 спроби.

Відхилення від протоколу: 3 спроби замість 5; перевірка між кроками Б — лише check_domain_model.py після кроку 1
(одна повторна спроба), кроки 2 і 3 людина не рецензувала. Тести — checks.py через інтерфейс системної операції.
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "solutions/common"))
import llm  # noqa: E402

PROTO = (HERE / "protocol.md").read_text(encoding="utf-8")
IFACE = PROTO.split("```text\n")[1].split("```")[0]
SPEC = (ROOT / "chapters/ch05/code/p54-uk/uc_specs_v3.md").read_text(encoding="utf-8")
UC1 = SPEC[SPEC.index("# UC1"):SPEC.index("# UC2")]
SYS = "Ти — інженер-програміст. Відповідай одним блоком коду, без пояснень."


def ask(name, prompt, seed):
    return llm.ask(HERE, name, prompt, seed=seed, temperature=0.7, num_predict=3500, num_ctx=12000, system=SYS)["content"]


def check(code, name):
    f = HERE / "answers" / name
    f.parent.mkdir(exist_ok=True)
    f.write_text(code, encoding="utf-8", newline="\n")
    r = subprocess.run([sys.executable, "-X", "utf8", str(HERE / "checks.py"), str(f)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=60)
    print(f"{name}:\n{r.stdout.strip()}{r.stderr.strip()[-300:]}")


sys.stdout.reconfigure(encoding="utf-8")
for i in (1, 2, 3):
    a = ask(f"A{i}", f"{UC1}\nРеалізуй цей прецедент мовою Python 3.12 одним модулем. {IFACE}", i)
    check(llm.code_block(a), f"A{i}.py")
    p1 = (f"{UC1}\nЗа текстом UC1 побудуй модель предметної області в PlantUML: лише поняття, атрибути, асоціації з "
          "кратностями; без операцій, видимості й навігованості.")
    m = llm.code_block(ask(f"B{i}-1", p1, i))
    mf = HERE / "answers" / f"B{i}_model.puml"
    mf.parent.mkdir(exist_ok=True)
    mf.write_text(m, encoding="utf-8", newline="\n")
    r = subprocess.run([sys.executable, str(ROOT / "tools/frozen-uk/check_domain_model.py"), str(mf)], capture_output=True,
                       text=True, encoding="utf-8")
    print(f"B{i} модель: check_domain_model код {r.returncode}")
    if r.returncode:
        m = llm.code_block(ask(f"B{i}-1r", f"{p1}\nПопередня відповідь:\n{m}\nПорушення:\n{r.stdout}\nВиправ.", i))
        mf.write_text(m, encoding="utf-8", newline="\n")
    s = llm.code_block(ask(f"B{i}-2", f"{UC1}\nМодель:\n{m}\nПобудуй SSD і контракт операції оформити_замовлення: "
                           "передумови Р1…, післяумови в пʼяти категоріях Лармана, вимога атомарності.", i))
    d = llm.code_block(ask(f"B{i}-3", f"Модель:\n{m}\nКонтракт:\n{s}\nРозподіли обовʼязки шаблонами GRASP: проєктна "
                           "діаграма послідовності і класів у PlantUML; кожне рішення обґрунтуй шаблоном.", i))
    c = ask(f"B{i}-4", f"Проєктна модель:\n{d}\nКонтракт:\n{s}\nРеалізуй проєктну модель мовою Python; у коментарях — "
            f"коди пунктів контракту. {IFACE}", i)
    check(llm.code_block(c), f"B{i}.py")

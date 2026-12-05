"""Завдання 4.3-2 і 4.3-3. Будує похідні моделі з артефактів книги і запускає всі перевірки розділу.

  python solutions/ch04/4.3/build.py
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P43 = ROOT / "chapters/ch04/code/p43-uk"
B = HERE / "v4b"
B.mkdir(exist_ok=True)
sys.stdout.reconfigure(encoding="utf-8")


def replace(text, old, new, count=1):
    assert text.count(old) == count, (old, text.count(old))
    return text.replace(old, new)


def write(path, text):
    path.write_text(text, encoding="utf-8", newline="\n")


sm = (P43 / "order_states_v4.puml").read_text(encoding="utf-8")
write(HERE / "order_states_uc4.puml", replace(sm, "доставлено --> [*]",
      "переданоКурʼєру --> неДоставлено : клієнтВідмовився\nнеДоставлено --> [*]\nдоставлено --> [*]"))
b = sm.replace("order_states_v4", "order_states_v4b")
write(B / "order_states_v4b.puml", replace(b, "скасувати / компенсуватиПродавцю\n",
                                           "скасувати / компенсуватиПродавцю; звільнитиКурʼєра\n", 2))
req = json.loads((P43 / "requirements_v4.json").read_text(encoding="utf-8"))
req["версія"] += " + СВ-28 (завдання 4.3-3)"
req["моделі"]["автомат"] = "order_states_v4b.puml"
rel = "../../../../chapters/ch04/code/p43-uk/"
for key in ("предметна_область", "ocl", "adr"):
    req["моделі"][key] = rel + req["моделі"][key]
req["моделі"]["c4"] = [rel + x for x in req["моделі"]["c4"]]
req["системні_вимоги"].append({
    "id": "СВ-28",
    "текст": "Коли замовлення з призначеним курʼєром скасовано в стані «готується» або «готово», система повинна "
             "звільнити призначеного курʼєра.",
    "тип": "функціональна", "батьківська": "ВЗС-06", "пріоритет": "must",
    "обґрунтування": "ADR-0007: інакше призначений курʼєр чекає на скасоване замовлення", "верифікація": "тест",
    "трасування": ["uc:UC5", "перехід:готується->скасовано", "перехід:готово->скасовано", "клас:Курʼєр"]})
write(B / "requirements_v4b.json", json.dumps(req, ensure_ascii=False, indent=1) + "\n")
specs = (P43 / "uc_specs_v2.md").read_text(encoding="utf-8")
write(B / "uc_specs_v3.md", replace(specs, "Вимоги: СВ-05, СВ-06, СВ-21", "Вимоги: СВ-05, СВ-06, СВ-21, СВ-28"))
st = (P43 / "stories_v2.feature").read_text(encoding="utf-8")
st = replace(st, "Прецедент: UC5, UC12; вимоги: СВ-21, СВ-07\n", "Прецедент: UC5, UC12; вимоги: СВ-21, СВ-07, СВ-28\n")
st = replace(st, "    І виконано дію «компенсуватиПродавцю»\n", """    І виконано дію «компенсуватиПродавцю»
    І виконано дію «звільнитиКурʼєра»

  Сценарій: курʼєра звільнено і під час скасування готового замовлення
    Дано замовлення в стані «готово»
    Коли відбувається подія «скасувати»
    Тоді замовлення в стані «скасовано»
    І виконано дію «звільнитиКурʼєра»
""")
write(B / "stories_v3.feature", st)

UC = [P43 / "uc_v3_client.puml", P43 / "uc_v3_seller_courier.puml"]
REQ4 = P43 / "requirements_v4.json"


def tool(name, *args):
    r = subprocess.run([sys.executable, str(ROOT / "tools" / name), *map(str, args)], capture_output=True,
                       encoding="utf-8")
    return r.stdout.rstrip() if r.stdout else r.stderr


def save(path, parts):
    text = "\n".join(parts) + "\n"
    write(path, text)
    keep = [x for x in text.splitlines() if x.startswith(("==", "[НІ", "      ", "Підсумок", "Виконання"))]
    print(f"--- {path.name}")
    print("\n".join(keep))


save(HERE / "uc6.out.txt", [tool("spec_check_uk.py", "uc", HERE / "uc6.md", REQ4, P43 / "order_states_v4.puml", *UC)])
save(HERE / "uc4.out.txt", [
    "== UC4 з розширеннями на автоматі версії 4",
    tool("spec_check_uk.py", "uc", HERE / "uc4_ext.md", REQ4, P43 / "order_states_v4.puml", *UC),
    "== те саме з переходом переданоКурʼєру → неДоставлено",
    tool("spec_check_uk.py", "uc", HERE / "uc4_ext.md", REQ4, HERE / "order_states_uc4.puml", *UC)])
v4b = [B / "requirements_v4b.json", B / "order_states_v4b.puml"]
save(B / "all.out.txt", [
    "== req_check", tool("req_check_uk.py", v4b[0]),
    "== uc_check", tool("uc_check_uk.py", v4b[0], *UC),
    "== spec_check uc", tool("spec_check_uk.py", "uc", B / "uc_specs_v3.md", *v4b, *UC),
    "== spec_check stories", tool("spec_check_uk.py", "stories", B / "stories_v3.feature", *v4b, *UC),
    "== негативна перевірка: нові історії на старому автоматі версії 4",
    tool("spec_check_uk.py", "stories", B / "stories_v3.feature", v4b[0], P43 / "order_states_v4.puml", *UC)])

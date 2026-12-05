"""FOR UKRAINIAN TEXT: recorded LLM experiment on Ukrainian requirements.

Завдання 9.1-3. Закономірності табл. 9.3 на іншому кейсі (бібліотека), два етапи: модель і OCL.

Еталон і знімки OCL — із завдання 9.2-4 (30 з 30 мутантів). Етап OCL: з моделлю класів (М) і без неї (Б),
по 3 прогони; для М — один раунд ремонту за повідомленнями рушія. Етап моделі: 3 прогони.
"""
import copy
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "solutions/common"))
import llm  # noqa: E402

HERE = Path(__file__).resolve().parent / "task3"
src = (ROOT / "solutions/ch09/9.2/task4_uk.py").read_text(encoding="utf-8")
L = {"__file__": str(ROOT / "solutions/ch09/9.2/task4_uk.py"), "__name__": "lib"}
exec(src, L)

RULES = {
    "Б1_строк": "Строк видачі — від 1 до 30 днів.",
    "Б2_поверненняПісляВидачі": "Книгу не можна повернути раніше дня видачі.",
    "Б3_продовжень": "Видачу можна продовжити не більше двох разів.",
    "Б4_борг": "Борг читача не буває відʼємним.",
    "Б5_блокування": "Читач із боргом понад 100 заблокований.",
    "Б6_ліміт": "Читач має на руках не більше 5 книг.",
    "Б7_заблокованийБезНових": "Заблокований читач не має неповернених книг.",
    "Б8_книгаОдному": "Книгу не можна видати двом одночасно.",
    "Б9_унікальнийКвиток": "Номер читацького квитка унікальний.",
    "Б10_рікДоВидачі": "Рік видання книги — від 1450 до 2026.",
}
SYS = "Ти — помічник бізнес-аналітика. Відповідай лише тим, що просять, без пояснень."
MODEL = (f"Модель класів (PlantUML):\n```plantuml\n{L['PUML']}```\nРолі: видача.читач, читач.видачі, видача.книга, "
         "книга.видачі. «Повернено» означає, що деньПовернення заданий.\n")
TAIL = ("Запиши кожне правило інваріантом OCL. Формат — рівно по два рядки на правило:\ncontext <Клас>\n"
        "inv <назва правила>: <вираз в один рядок>\nПравила:\n" + "\n".join(f"{k}: {v}" for k, v in RULES.items()))

tmp = Path(tempfile.mkdtemp()) / "lib.puml"
tmp.write_text(L["PUML"], encoding="utf-8")
model = L["Model"](L["parse_domain"](str(tmp)), L["ROLES"])
worlds = [L["World"](model, copy.deepcopy(s), "2026-01-01T00:00", 1) for _, s in L["snapshots"]()]


def vector(cls, expr):
    ast = L["ocl_parse"](expr)
    out = []
    for w in worlds:
        ev = L["Evaluator"](w)
        out.append(all([bool(ev.ev(ast, {"self": r})) for r in w.all_instances(cls)]))
    return out


def score(answer):
    found, ctx = {}, None
    for line in answer.splitlines():
        line = line.strip().strip("`")
        if line.startswith("context"):
            ctx = line.split()[1].rstrip(":")
        m = re.match(r"inv\s+(Б\d+)\w*\s*:\s*(.+)", line)
        if m:
            found[m.group(1)] = (ctx, m.group(2).strip())
    res, errors = {}, {}
    for name, cls, ref, _ in L["INV"]:
        k = name.split("_")[0]
        if k not in found:
            res[k], errors[k] = "немає", "правила немає у відповіді"
            continue
        try:
            res[k] = "правильно" if vector(found[k][0], found[k][1]) == vector(cls, ref) else "хибний зміст"
        except Exception as e:  # noqa: BLE001
            res[k], errors[k] = "недійсний", f"{found[k][1]} -> {str(e)[:100]}"
    return res, errors


def call(name, prompt, t, seed):
    return llm.ask(HERE, name, prompt, seed=seed, temperature=t, num_predict=1500, num_ctx=8192, system=SYS)["content"]


def show(label, res):
    v = list(res.values())
    print(f"{label:14} дійсних {v.count('правильно') + v.count('хибний зміст'):2}/10, правильних {v.count('правильно'):2}/10  "
          + " ".join(f"{k}:{x}" for k, x in res.items() if x != "правильно"))


sys.stdout.reconfigure(encoding="utf-8")
print("== Етап OCL")
for t, seed in ((0.0, 1), (0.7, 2), (0.7, 3)):
    show(f"Б (без) s{seed}", score(call(f"ocl-b-s{seed}", TAIL, t, seed))[0])
    first = call(f"ocl-m-s{seed}", MODEL + TAIL, t, seed)
    res, err = score(first)
    show(f"М (модель) s{seed}", res)
    if err:
        fix = (MODEL + TAIL + f"\n\nТвоя попередня відповідь:\n{first}\n\nРушій OCL повідомив про помилки:\n"
               + "\n".join(f"{k}: {v}" for k, v in err.items()) + "\nВиправ і наведи всі 10 інваріантів.")
        show(f"М+ремонт s{seed}", score(call(f"ocl-r-s{seed}", fix, t, seed))[0])
print("== Етап моделі")
DESC = ("Бібліотека. Читач отримує книги за читацьким квитком. Видача має строк у днях, її можна продовжити. За "
        "прострочення нараховується борг; боржників блокують. Книга має інвентарний номер і рік видання.")
for t, seed in ((0.0, 1), (0.7, 2), (0.7, 3)):
    a = call(f"model-s{seed}", f"Опис:\n{DESC}\n\nПобудуй модель предметної області одним блоком ```plantuml``` "
             "(класи, атрибути, асоціації з кратностями). Не додавай того, чого немає в описі.", t, seed)
    print(f"s{seed}: класи: {re.findall(r'class +\"?([^\s\"{]+)', a)}; асоціацій: {len(re.findall(r'--|o-|[*]-', a))}")

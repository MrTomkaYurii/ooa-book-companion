"""Завдання 3.2-5. OCL від LLM для п’яти бізнес-правил: лише з описом і з моделлю PlantUML.

  python solutions/ch03/3.2/llm_ocl.py     — по 3 прогони на умову (кеш у runs/) і перевірка Eclipse OCL

Кожен вираз перевіряється двічі: розбір за моделлю і обчислення на прикладах, що мають давати true і false.
«Коректний» — розібрано й усі приклади дали очікуваний результат.
"""
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "frozen-uk"))  # FOR UKRAINIAN TEXT: frozen helpers
from oclkit_uk import DOMAIN, ТУТ, ocl, order, spec  # noqa: E402

sys.path.insert(0, str(ТУТ.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from llm import ask  # noqa: E402

RULES = {
    "R1": "У кожному замовленні є принаймні одна позиція.",
    "R2": "Кількість у кожній позиції замовлення більша за нуль.",
    "R3": "Сума замовлення (кількість × ціна за всіма позиціями) не менша за мінімальну суму продавця.",
    "R4": "Якщо в доставки вказано фактичний час, то для неї призначено курʼєра.",
    "R5": "У замовленні немає двох позицій з тим самим товаром.",
}


def model_text():
    rows = [r.split("\t") for r in spec(DOMAIN).splitlines()]
    out = []
    for r in rows:
        if r[0] == "C":
            kind = "enum" if r[2] == "enum" else "class"
            body = [x[2] for x in rows if x[0] == "L" and x[1] == r[1]]
            body += [f"{x[2]} : {x[3]}" + (" [0..1]" if x[4] == "0" else "") for x in rows if x[0] == "A" and x[1] == r[1]]
            out.append(f"{kind} {r[1]} {{\n" + "".join(f"  {b}\n" for b in body) + "}")
    out.append("' асоціації: клас.роль : ціль [кратність]")
    out += [f"' {r[1]}.{r[2]} : {r[3]} [{r[4]}..{'*' if r[5] == '-1' else r[5]}]" for r in rows if r[0] == "R"]
    return "@startuml\n" + "\n".join(out) + "\n@enduml"


def prompt(with_model):
    p = ("Запиши мовою OCL 2.4 інваріанти для пʼяти бізнес-правил платформи замовлення й доставки їжі.\n"
         + "\n".join(f"{k}. {v}" for k, v in RULES.items())
         + "\nФормат: кожен інваріант окремо у вигляді\ncontext <Клас> inv <R1..R5>: <вираз>\n"
           "Відповідь — лише ці інваріанти в одному блоці ```, без пояснень.")
    return p + ("\n\nМодель:\n" + model_text() if with_model else "")


def delivery(name, actual, courier):
    rows = [("OBJ", name, "Доставка")]
    if actual:
        rows += [("OBJ", name + "-ф", "ДатаЧас"), ("SET", name + "-ф", "значення", "2026-05-01T13:00"),
                 ("SET", name, "фактичнийЧас", name + "-ф")]
    if courier:
        rows += [("OBJ", name + "-к", "Курʼєр"), ("SET", name, "курʼєр", name + "-к")]
    return rows


CASES = {  # правило: [(обʼєкт, команди, очікуваний результат)]
    "R1": [("a1", order("a1", [(1, 300, "піца")]), True), ("a0", order("a0", []), False)],
    "R2": [("b1", order("b1", [(2, 150, "піца")]), True), ("b0", order("b0", [(0, 150, "піца"), (2, 150, "сік")]), False)],
    "R3": [("c1", order("c1", [(2, 150, "піца")]), True), ("c2", order("c2", [(2, 100, "піца")]), True),
           ("c0", order("c0", [(1, 120, "піца")]), False), ("c3", order("c3", [(3, 90, "піца")]), True)],
    "R4": [("d1", delivery("d1", True, True), True), ("d2", delivery("d2", False, False), True),
           ("d0", delivery("d0", True, False), False)],
    "R5": [("e1", order("e1", [(2, 150, "піца"), (1, 80, "сік")]), True),
           ("e0", order("e0", [(1, 150, "піца"), (1, 150, "піца")]), False)],
}


def invariants(text):
    text = re.sub(r"```\w*", "", text)
    found = {}
    for m in re.finditer(r"context\s+(\S+)\s+inv\s+(R\d)\s*\w*\s*:(.*?)(?=\bcontext\b|\Z)", text, re.S):
        body = " ".join(re.sub(r"--.*", "", line) for line in m.group(3).splitlines())
        found.setdefault(m.group(2), (m.group(1), " ".join(body.split())))
    return found


def classify(message):
    if "Unrecognized variable" in message or "Cannot find property" in message:
        return "О1 неіснуюча властивість чи операція"
    if "Unknown enumeration" in message:
        return "О4 неіснуючий літерал"
    if "Cannot find operation" in message:
        return "О1/О2 операція не для цього типу"
    if "немає класу" in message:
        return "О1 неіснуючий клас"
    return "синтаксис та інше"


def evaluate(found):
    script, plan = [], []
    for key in RULES:
        if key in found:
            script.append(("INV", key, *found[key]))
            context = found[key][0]
            for name, rows, _expected in CASES[key]:
                script += rows
                # інваріант обчислюється на всіх обʼєктах класу з контексту в цьому прикладі
                targets = [r[1] for r in rows if r[0] == "OBJ" and r[2] == context]
                plan.append((key, name, targets))
                script += [("CHECK", key, t) for t in targets]
    out = [line.split("\t") for line in ocl(script)] if script else []
    result = {}
    for key in RULES:
        if key not in found:
            result[key] = ("немає у відповіді", "")
            continue
        parse = next(x for x in out if x[:2] == ["PARSE", key])
        if parse[2] != "ok":
            result[key] = ("не розбирається: " + classify(parse[3]), parse[3])
            continue
        wrong = []
        for name, _rows, expected in CASES[key]:
            targets = next(t for k, n, t in plan if (k, n) == (key, name))
            values = [next((x[3] for x in out if x[:3] == ["CHECK", key, t]), "помилка обчислення") for t in targets]
            bad = [v for v in values if v not in ("true", "false")]
            got = bad[0] if bad else ("false" if "false" in values else "true") if values else "немає обʼєктів контексту"
            if got != str(expected).lower():
                wrong.append(f"{name}: {got}, очікувано {str(expected).lower()}")
        result[key] = ("коректний" if not wrong else "розбирається, але хибний", "; ".join(wrong))
    return result


if __name__ == "__main__":
    (ТУТ / "llm_ocl_prompt.txt").write_text(prompt(True), encoding="utf-8", newline="\n")
    summary = {}
    for cond, with_model in (("опис", False), ("модель", True)):
        for seed in (1, 2, 3):
            rec = ask(ТУТ, f"ocl_{'model' if with_model else 'text'}_s{seed}", prompt(with_model), seed=seed)
            found = invariants(rec["content"])
            print(f"== умова «{cond}», прогін {seed}")
            for key, (verdict, detail) in evaluate(found).items():
                summary.setdefault(cond, Counter())[verdict] += 1
                ctx, expr = found.get(key, ("—", "—"))
                print(f"   {key} {verdict:<52} {ctx}: {expr[:90]}")
                if detail:
                    print(f"        {detail[:150]}")
    print("== Підсумок (15 виразів на умову)")
    for cond, c in summary.items():
        print(f"   {cond}: " + "; ".join(f"{k} — {v}" for k, v in sorted(c.items())))

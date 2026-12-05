"""FOR UKRAINIAN TEXT: recorded LLM experiment on the Ukrainian model and specifications.

Завдання 7.4-6. Три нові бізнес-правила: генерація, знімки, рецензія, повторна валідація простору знімків.

Модель v6 доповнено атрибутом Товар.вага (кг). Відповіді на знімки («допустимо чи ні») записано в CASES
до запуску моделі; їх давав розв’язувач у ролі аналітика, а не замовник.
Запит — стратегія П книги (повна модель і приклади), qwen3:14b, зерна 1–3.
"""
import contextlib
import copy
import io
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for p in ("chapters/ch07/code/p73-uk", "chapters/ch07/code/p74", "tools", "solutions/common"):
    sys.path.insert(0, str(ROOT / p))
import llm  # noqa: E402
import model_validate as mv  # noqa: E402
import ocl_llm as L  # noqa: E402
from ssd_check_uk import ocl_parse  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding="utf-8")

RULES = {
    "БР1": ("Замовлення", "Якщо курʼєр доставки пересувається велосипедом, загальна вага товарів замовлення "
            "(вага товару, помножена на кількість) не перевищує 3 кг.",
            "self.доставка.курʼєр <> null and self.доставка.курʼєр.транспорт = Транспорт::велосипед implies "
            "self.позиції->collect(п | п.товар.вага * п.кількість)->sum() <= 3"),
    "БР2": ("Замовлення", "У замовленні не більше 20 одиниць товару (сума кількостей усіх позицій).",
            "self.позиції->collect(п | п.кількість)->sum() <= 20"),
    "БР3": ("Клієнт", "Клієнт має не більше трьох незавершених замовлень; завершеними є доставлені й скасовані.",
            "self.замовлення->select(з | з.статус <> СтатусЗамовлення::доставлено and "
            "з.статус <> СтатусЗамовлення::скасовано)->size() <= 3"),
}

DOMAIN = Path(mv.DOMAIN).read_text(encoding="utf-8").replace("class Товар {", "class Товар {\n  вага : Real")
TMP = Path(tempfile.mkdtemp())
(TMP / "domain.puml").write_text(DOMAIN, encoding="utf-8")
mv.DOMAIN = TMP / "domain.puml"
for oid, w in (("т1", 0.8), ("т2", 0.5), ("т3", 1.2)):
    mv.SNAP0["обʼєкти"][oid]["вага"] = w
BASE_OCL = Path(mv.OCL).read_text(encoding="utf-8")


def invariants(text):
    body = llm.code_block(text.replace("<OCL>", "```ocl\n").replace("</OCL>", "\n```"))
    import re
    m = re.search(r"inv[^:\n]*:(?!:)(.*)", re.sub(r"--.*", "", body), re.S)
    return (m.group(1) if m else body).strip()


def space(rule_id=None, expr=None):
    """Запустити команду space з додатковим інваріантом; повернути рядки звіту."""
    text = BASE_OCL
    if rule_id:
        text += f"\ncontext {RULES[rule_id][0]}\ninv {rule_id}_нове: {expr}\n"
    (TMP / "m.ocl").write_text(text, encoding="utf-8")
    mv.OCL = TMP / "m.ocl"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mv.cmd_space(None)
    return buf.getvalue()


def order(courier=None, qty=(1, 1), status="готується", others=()):
    """Знімок з одним замовленням; others — статуси інших замовлень того самого клієнта."""
    def f(o, links):
        o["пз1"]["кількість"], o["пз2"]["кількість"] = qty
        for i, st in enumerate(others, 2):
            mv.second_order(f"З-{i:04}", f"{7000 + i}")(o, links)
            for old in ("з2", "пз3", "дос2"):
                new = f"{old}_{i}"
                o[new] = o.pop(old)
                links[:] = [[new if x == old else x for x in ln] for ln in links]
            o[f"з2_{i}"]["статус"] = st
    return mv.order_snapshot(status, "готівка", courier, None, "немає", "12:45", f)


# (опис, знімок, чи допустимо) — вага: піца 0,8 кг, лимонад 0,5 кг; кр1 — велосипед, кр2 — автомобіль
CASES = {
    "БР1": [("велосипед, 1,3 кг", order("кр1"), True), ("велосипед, 2,9 кг", order("кр1", (3, 1)), True),
            ("велосипед, 3,4 кг", order("кр1", (3, 2)), False), ("автомобіль, 3,4 кг", order("кр2", (3, 2)), True),
            ("без курʼєра, 3,4 кг", order(None, (3, 2)), True)],
    "БР2": [("2 одиниці", order(), True), ("рівно 20", order(qty=(10, 10)), True),
            ("21 одиниця", order(qty=(11, 10)), False)],
    "БР3": [("1 незавершене", order(), True), ("рівно 3", order(others=["створено"] * 2), True),
            ("4 незавершені", order(others=["створено"] * 3), False),
            ("3 незавершені й 2 завершені", order(others=["створено", "створено", "доставлено", "скасовано"]), True)],
}


def verdicts(rid, expr):
    """Чи збігається кандидат з відповідями на всіх знімках правила."""
    model, _, _ = mv.load()
    try:
        ast = ocl_parse(expr)
    except Exception:
        return "не розбирається"
    got = []
    for _, snap, _ in CASES[rid]:
        w = mv.World(model, snap, mv.CLOCK0, 5)
        w.__class__ = L.OracleWorld
        got.append(L.holds(RULES[rid][0], ast, w))
    if "E" in got:
        return f"не обчислюється на {got.count('E')} з {len(got)} знімків"
    bad = [d for (d, _, ok), v in zip(CASES[rid], got) if ok != v]
    return "усі знімки збігаються" if not bad else "розбіжність: " + "; ".join(bad)


def main():
    print("Повторна валідація простору з трьома еталонними правилами")
    text = BASE_OCL + "".join(f"\ncontext {c}\ninv {k}_нове: {e}\n" for k, (c, _, e) in RULES.items())
    (TMP / "m.ocl").write_text(text, encoding="utf-8")
    mv.OCL = TMP / "m.ocl"
    mv.cmd_space(None)
    print("\nЗнімки з відповідями (еталонні вирази)")
    for rid in RULES:
        print(f"  {rid}: {verdicts(rid, RULES[rid][2])}")
    model_text = L.model_text().replace("class Товар {", "class Товар {\n  вага : Real")
    for rid, (ctx, spec, ref) in RULES.items():
        prompt = (f"Модель класів (PlantUML):\n{model_text}\n\nВимога: {spec}\n\n"
                  f"Запиши один інваріант OCL 2.4 з контекстом {ctx} у блоці ```ocl```:\ncontext {ctx}\ninv {rid}: ...\n"
                  "Імена ролей — назви класів з малої літери; літерали переліків — Перелік::літерал.")
        for seed in (1, 2, 3):
            ans = llm.ask(HERE, f"task6-{rid}-s{seed}", prompt, seed=seed, num_predict=500)["content"]
            print(f"\n{rid}, зерно {seed}: {' '.join(invariants(ans).split())}")
            print(f"   → {verdicts(rid, invariants(ans))}")


main()

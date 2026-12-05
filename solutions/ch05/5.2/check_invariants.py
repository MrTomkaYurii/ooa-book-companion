"""Завдання 5.2-1, 5.2-2, 5.2-3. Інваріанти платежів, відгуків і промокодів та діаграма обʼєктів самовивозу.

  python solutions/ch05/5.2/check_invariants.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "ch03/3.2/frozen-uk"))
sys.stdout.reconfigure(encoding="utf-8")
from oclkit_uk import ocl  # noqa: E402

MODEL, CFG = HERE / "domain_reviews.puml", HERE / "roles.json"
OK = "п.результат = РезультатПлатежу::успішний"
PAID = f"self.платежі->select(п | п.вид = ВидПлатежу::оплата and {OK})"
BACK = f"self.платежі->select(п | п.вид = ВидПлатежу::повернення and {OK})"
INV = {  # код: (контекст, назва, вираз)
    "ПЛ1": ("Замовлення", "оплат не більше за суму", f"{PAID}->collect(п | п.сума)->sum() <= self.сума"),
    "ПЛ2": ("Замовлення", "повернуто не більше сплаченого",
            f"{BACK}->collect(п | п.сума)->sum() <= {PAID}->collect(п | п.сума)->sum()"),
    "ПЛ3": ("Замовлення", "«оплачено» має успішну оплату",
            f"self.статус = СтатусЗамовлення::оплачено implies {PAID}->notEmpty()"),
    "ПЛ4": ("Замовлення", "повернення тим самим способом",
            f"{BACK}->forAll(в | {PAID}->exists(о | о.спосіб = в.спосіб))"),
    "СУ": ("Замовлення", "сума з урахуванням знижки",
           "self.сума = self.позиції->collect(п | п.кількість * п.ціна)->sum() - "
           "self.застосування->collect(з | з.сумаЗнижки)->sum()"),
    "ВГ1": ("Відгук", "лише на доставлене", "self.замовлення.статус = СтатусЗамовлення::доставлено"),
    "ВГ2": ("Відгук", "автор — замовник", "self.клієнт = self.замовлення.клієнт"),
    "ВГ3": ("Відгук", "оцінка 1..5", "self.оцінка >= 1 and self.оцінка <= 5"),
    "ПК1": ("Промокод", "ліміт застосувань", "self.застосування->size() <= self.лімітЗастосувань"),
    "ПК2": ("Промокод", "відсоток 1..100", "self.знижкаВідсотків >= 1 and self.знижкаВідсотків <= 100"),
    "ПК3": ("ЗастосуванняПромокоду", "знижка в межах позицій",
            "self.сумаЗнижки >= 0 and self.сумаЗнижки <= "
            "self.замовлення.позиції->collect(п | п.кількість * п.ціна)->sum()"),
}


def obj(name, cls, **values):
    return [("OBJ", name, cls)] + [("SET", name, k, v) for k, v in values.items()]


def payment(order, name, amount, kind="оплата", result="успішний", method="картка"):
    return obj(name, "Платіж", сума=amount, вид=kind, результат=result, спосіб=method) + [("ADD", order, "платежі", name)]


def base(tag, status="оплачено", total=300, client="клієнт"):
    rows = obj(f"{tag}-к", "Клієнт") + obj(tag, "Замовлення", статус=status, сума=total, клієнт=f"{tag}-к")
    rows += obj(f"{tag}-п", "ПозиціяЗамовлення", кількість=2, ціна=150, замовлення=tag) + [("ADD", tag, "позиції", f"{tag}-п")]
    return rows


CASES = []  # (опис, команди, {код: (обʼєкт, очікуване)})
r = base("a") + payment("a", "a1", 300, result="відхилений") + payment("a", "a2", 300)
CASES.append(("самовивіз: відхилена і успішна спроби", r, {k: ("a", True) for k in ("ПЛ1", "ПЛ2", "ПЛ3", "ПЛ4", "СУ")}))
r = base("b") + payment("b", "b1", 300, result="відхилений")
CASES.append(("статус «оплачено», а оплата лише відхилена", r, {"ПЛ3": ("b", False)}))
r = base("c") + payment("c", "c1", 300) + payment("c", "c2", 300)
CASES.append(("подвійне списання", r, {"ПЛ1": ("c", False)}))
r = base("d", "скасовано") + payment("d", "d1", 300) + payment("d", "d2", 400, kind="повернення")
CASES.append(("повернуто більше, ніж сплачено", r, {"ПЛ2": ("d", False)}))
r = base("e", "скасовано") + payment("e", "e1", 300) + payment("e", "e2", 300, kind="повернення", method="гаманець")
CASES.append(("повернення іншим способом", r, {"ПЛ2": ("e", True), "ПЛ4": ("e", False)}))
r = base("f", "доставлено") + obj("f-в", "Відгук", оцінка=5, замовлення="f", клієнт="f-к")
CASES.append(("коректний відгук", r, {k: ("f-в", True) for k in ("ВГ1", "ВГ2", "ВГ3")}))
r = base("g", "готується") + obj("g-чужий", "Клієнт") + obj("g-в", "Відгук", оцінка=6, замовлення="g", клієнт="g-чужий")
CASES.append(("відгук чужого клієнта на недоставлене, оцінка 6", r, {k: ("g-в", False) for k in ("ВГ1", "ВГ2", "ВГ3")}))
r = base("h", total=270) + obj("h-код", "Промокод", знижкаВідсотків=10, лімітЗастосувань=1) \
    + obj("h-з", "ЗастосуванняПромокоду", сумаЗнижки=30, замовлення="h") \
    + [("SET", "h", "застосування", "h-з"), ("SET", "h-з", "промокод", "h-код"), ("ADD", "h-код", "застосування", "h-з")]
CASES.append(("промокод зі знижкою 30 (сума 270)", r, {"СУ": ("h", True), "ПК1": ("h-код", True), "ПК2": ("h-код", True),
                                                      "ПК3": ("h-з", True)}))
r = base("i", total=300) + obj("i-код", "Промокод", знижкаВідсотків=150, лімітЗастосувань=0) \
    + obj("i-з", "ЗастосуванняПромокоду", сумаЗнижки=500, замовлення="i") \
    + [("SET", "i", "застосування", "i-з"), ("SET", "i-з", "промокод", "i-код"), ("ADD", "i-код", "застосування", "i-з")]
CASES.append(("перевищені ліміт, відсоток і знижка", r, {"СУ": ("i", False), "ПК1": ("i-код", False),
                                                        "ПК2": ("i-код", False), "ПК3": ("i-з", False)}))

script = [("INV", code, ctx, expr) for code, (ctx, _n, expr) in INV.items()]
for _title, rows, expected in CASES:
    script += rows + [("CHECK", code, target) for code, (target, _v) in expected.items()]
out = [x.split("\t") for x in ocl(script, MODEL, CFG)]
bad_parse = [x for x in out if x[0] in ("PARSE", "ERROR") and x[2] != "ok"]
print(f"Інваріантів: {len(INV)}; не розібрано: {len(bad_parse)}")
for x in bad_parse:
    print("   " + " ".join(x))
total = wrong = 0
for title, _rows, expected in CASES:
    results = []
    for code, (target, value) in expected.items():
        got = next((x[3] for x in out if x[:3] == ["CHECK", code, target]), "немає")
        total += 1
        wrong += got != str(value).lower()
        results.append(f"{code}={got}" + ("" if got == str(value).lower() else f" (очікувано {str(value).lower()}!)"))
    print(f"   {title:<48} {', '.join(results)}")
print(f"Перевірок: {total}; не збіглося з очікуваним: {wrong}")

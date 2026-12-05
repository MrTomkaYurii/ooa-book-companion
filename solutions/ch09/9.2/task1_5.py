"""FOR UKRAINIAN TEXT: recorded experiment on the Ukrainian model, prompts and answers.

Завдання 9.2-1 (AUC з навігацією і без) та 9.2-5 (скільки завдань потрібно знаковому тесту).

  python solutions/ch09/9.2/task1_5.py
"""
import math
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "chapters/ch09/code/p92-uk"))
sys.path.insert(0, str(ROOT / "tools"))
import eval_study as e  # noqa: E402
from ocl_mini_uk import names_in, parse  # noqa: E402
from ssd_check_uk import Model, parse_contracts, parse_domain  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
P72 = ROOT / "chapters/ch07/code/p72-uk"
domain = parse_domain(P72 / "domain_v6.puml")
roles, _, _ = parse_contracts(P72 / "contracts_v5.ct")
ROLE_NAMES = {role for _, role in Model(domain, roles).roles}

# ---------------------------------------------------------------- 9.2-1
print("===== Завдання 1. AUC метрик: інваріанти з навігацією і без неї")


def navigates(task):
    """Чи ходить ЕТАЛОННИЙ вираз асоціаціями (імʼя ролі після крапки)."""
    text = e.ref_body(task)
    return any(f".{role}" in text for role in ROLE_NAMES)


invariants = sorted({t for t in e.TASKS if e.REFS[t]["text"].lstrip().startswith("context") and " inv" in e.REFS[t]["text"]})
other = sorted(set(e.TASKS) - set(invariants))
with_nav = [t for t in invariants if navigates(t)]
without = [t for t in invariants if not navigates(t)]
print(f"   завдань {len(e.TASKS)}: інваріантів {len(invariants)}, інших {len(other)} {other}")
print(f"   з навігацією {len(with_nav)}: {', '.join(with_nav)}")
print(f"   без навігації {len(without)}: {', '.join(without)}")
rows = [r for r in e.rows() if r["valid"]]
metric = e.METRICS["тріграмна косинусна"]
for r in rows:
    r["sim"] = metric(e.O.body_only(r["ocl"]), e.ref_body(r["id"]))


def cluster_interval(group, name, n=3000):
    """Бутстреп за ЗАВДАННЯМИ (кандидати одного завдання не незалежні)."""
    tasks = sorted({r["id"] for r in group})
    by = {t: [r for r in group if r["id"] == t] for t in tasks}
    random.seed(3)
    values = []
    for _ in range(n):
        sample = [r for t in random.choices(tasks, k=len(tasks)) for r in by[t]]
        if len({r["ok"] for r in sample}) == 2:
            values.append(e.auc([r[name] for r in sample], [r["ok"] for r in sample]))
    values.sort()
    return values[int(0.025 * len(values))], values[int(0.975 * len(values))]


print(f"   {'група':16} {'кандидатів':>10} {'правильних':>10} {'AUC':>6} {'95 % інтервал':>16} "
      f"{'сер. схож. прав./хибн.':>24}")
for label, tasks in (("з навігацією", with_nav), ("без навігації", without), ("усі інваріанти", invariants)):
    group = [r for r in rows if r["id"] in tasks]
    ok = [r["sim"] for r in group if r["ok"]]
    bad = [r["sim"] for r in group if not r["ok"]]
    low, high = cluster_interval(group, "sim")
    print(f"   {label:16} {len(group):>10} {len(ok):>10} {e.auc([r['sim'] for r in group], [r['ok'] for r in group]):>6.3f} "
          f"{f'{low:.2f}–{high:.2f}':>16} {f'{statistics.mean(ok):.3f} / {statistics.mean(bad):.3f}':>24}")
print("   частка правильних за завданнями без навігації: "
      + ", ".join(f"{t} {sum(r['ok'] for r in rows if r['id'] == t)}/{sum(r['id'] == t for r in rows)}" for t in without))

# ---------------------------------------------------------------- 9.2-5
print("===== Завдання 5. Знаковий тест при співвідношенні «краще : гірше» = 4 : 0 на 25 завдань")


def sign_p(better, worse):
    n = better + worse
    tail = sum(math.comb(n, i) for i in range(max(better, worse), n + 1)) / 2 ** n
    return min(1.0, 2 * tail)


print(f"   перевірка таблиці книги: p(4, 0) = {sign_p(4, 0):.3f}")
needed = next(k for k in range(1, 50) if sign_p(k, 0) < 0.05)
bonferroni = next(k for k in range(1, 50) if sign_p(k, 0) < 0.05 / 4)
rate = 4 / 25
print(f"   без погіршень потрібно покращень: {needed} (p = {sign_p(needed, 0):.4f}); "
      f"з поправкою Бонферроні на 4 порівняння: {bonferroni} (p = {sign_p(bonferroni, 0):.4f})")
for label, k in (("без поправки", needed), ("з поправкою", bonferroni)):
    expected = math.ceil(k / rate)

    def power(n, k=k):
        return 1 - sum(math.comb(n, i) * rate ** i * (1 - rate) ** (n - i) for i in range(k))

    strong = next(n for n in range(k, 2000) if all(power(m) >= 0.8 for m in range(n, n + 3)))
    print(f"   {label}: у СЕРЕДНЬОМУ {k} покращень дають {expected} завдань (імовірність значущості "
          f"{power(expected):.0%}); щоб отримати значущість з імовірністю 80 % — {strong} завдань")
for worse_rate in (0.02, 0.04):
    random.seed(1)

    def power_two(n, trials=20000):
        hits = 0
        for _ in range(trials):
            draws = random.choices((1, -1, 0), (rate, worse_rate, 1 - rate - worse_rate), k=n)
            b, w = draws.count(1), draws.count(-1)
            hits += b > w and sign_p(b, w) < 0.05
        return hits / trials

    n = next(n for n in range(30, 600, 5) if power_two(n, 4000) >= 0.8)
    print(f"   якщо погіршення все ж бувають ({worse_rate:.0%} завдань): для 80 % потрібно близько {n} завдань")

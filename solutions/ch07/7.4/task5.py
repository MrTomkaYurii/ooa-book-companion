"""FOR UKRAINIAN TEXT: recorded LLM experiment on the Ukrainian model and specifications.

Завдання 7.4-5. Оракул перед- і постумов на парах станів «до — після».

Стани «до» — досяжні стани замовлення (пошук підрозділу 7.3). Передумова кандидата порівнюється з еталонною
на всіх станах. Для станів, де еталонна передумова істинна, виконується ефект контракту та його мутанти;
постумова кандидата має давати на кожній парі те саме значення, що й еталонна (Q1 і Q2).
Кандидати — 10 відповідей qwen3:14b (температура 0,4, зерна 1–10), кеш у runs/.
"""
import collections
import re
import sys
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
OP = "скасуватиЗамовлення"

SPEC = ("Операція скасуватиЗамовлення() класу Замовлення (її викликає клієнт). Клієнт може скасувати замовлення, "
        "лише поки воно створене або оплачене. Після операції замовлення скасоване. Якщо до операції замовлення "
        "було оплачене, клієнтові оформлено повернення всієї суми замовлення.")


def mutate(nodes):
    """Мутанти ефекту: вилучення кожної дії, заміни значень і зняття умови."""
    for i, (ln, text, kids) in enumerate(nodes):
        yield f"без «{text}»", nodes[:i] + nodes[i + 1:]
        for name, sub in mutate(kids):
            yield name, nodes[:i] + [(ln, text, sub)] + nodes[i + 1:]
        for old, new in (("ВидПлатежу::повернення", "ВидПлатежу::оплата"), ("гроші(замовлення.сумаЗначення", "гроші(100"),
                         ("СтатусЗамовлення::скасовано", "СтатусЗамовлення::доставлено")):
            if old in text:
                yield f"{old} → {new}", nodes[:i] + [(ln, text.replace(old, new), kids)] + nodes[i + 1:]
        if text.startswith("якщо"):
            yield "умову знято", nodes[:i] + kids + nodes[i + 1:]


def as_oracle(w):
    w2 = w.snapshot()
    w2.__class__ = L.OracleWorld
    return w2


def value(ast, w, old=None):
    ev = mv.Evaluator(w)
    w.pre = old
    z = mv.Ref("з1")
    try:
        return bool(ev.ev(ast, {"self": z, "замовлення": z}))
    except Exception:  # вираз кандидата не обчислюється
        return "E"


def build_pairs(model, contracts):
    cmap = {c.name: c for c in contracts}
    c = cmap[OP]
    seen = mv.explore(model, contracts)[0]
    states = list(seen.values())
    ref_pre = [all(mv.Evaluator(w).ev(a, {"замовлення": mv.Ref("з1")}) for _, a, _, _ in c.pre) for w in states]
    variants = [("еталонний ефект", c.effect)] + list(mutate(c.effect))
    pairs = []
    for w, ok in zip(states, ref_pre):
        if not ok:
            continue
        for name, eff in variants:
            old, new = as_oracle(w), as_oracle(w)
            new.pre, new.new = old, set()
            try:
                mv.run_effect(new, eff, {"замовлення": mv.Ref("з1")}, [])
            except mv.OclError:
                continue
            pairs.append((name, old, new))
    ref_post = [all(value(a, new, old) is True for _, a, _, _ in c.post) for _, old, new in pairs]
    return states, ref_pre, variants, pairs, ref_post


def parse(text):
    body = llm.code_block(text)
    body = re.sub(r"--.*", "", body)
    parts = re.split(r"^\s*(pre|post)\b[^:\n]*:(?!:)", body, flags=re.M)
    out = {"pre": [], "post": []}
    for kind, expr in zip(parts[1::2], parts[2::2]):
        out[kind].append(expr.strip())
    return out


def judge(exprs, evaluate, ref):
    """Вердикт кон'юнкції виразів відносно еталона."""
    if not exprs:
        return "відсутня", None
    try:
        asts = [ocl_parse(e) for e in exprs]
    except Exception:
        return "недійсна", None
    vec = []
    for i in range(len(ref)):
        vals = [evaluate(a, i) for a in asts]
        vec.append("E" if "E" in vals else all(vals))
    if "E" in vec:
        return "не обчислюється", None
    extra = sum(v and not r for v, r in zip(vec, ref))     # кандидат пропускає те, що еталон відхиляє
    missed = sum(r and not v for v, r in zip(vec, ref))    # кандидат відхиляє те, що еталон приймає
    kind = ("еквівалентна" if not extra and not missed else "слабша" if not missed
            else "сильніша" if not extra else "несумісна")
    first = next((i for i, (v, r) in enumerate(zip(vec, ref)) if v != r), None)
    return kind, first


def main():
    model, contracts, _ = mv.load()
    states, ref_pre, variants, pairs, ref_post = build_pairs(model, contracts)
    killed = {n for (n, _, _), r in zip(pairs, ref_post) if not r}
    print(f"Станів «до»: {len(states)}, з них передумова істинна у {sum(ref_pre)}")
    print(f"Варіантів ефекту: {len(variants)} (мутантів {len(variants) - 1}); пар «до — після»: {len(pairs)}")
    print(f"Еталонна постумова відхиляє мутантів: {len(killed)} з {len(variants) - 1}")
    print("Невиявлені еталоном:", "; ".join(n for n, _ in variants[1:] if n not in killed) or "немає")

    prompt = (f"Модель класів (PlantUML):\n{L.model_text()}\n\n{SPEC}\n\n"
              "Запиши передумову й постумови операції мовою OCL 2.4 у блоці ```ocl``` у вигляді:\n"
              "context Замовлення::скасуватиЗамовлення()\npre П: ...\npost Q1: ...\n"
              "Використовуй лише імена з моделі; літерали переліків записуй як Перелік::літерал.")
    stats = collections.defaultdict(collections.Counter)
    for seed in range(1, 11):
        text = llm.ask(HERE, f"task5-s{seed}", prompt, seed=seed, num_predict=800)["content"]
        cand = parse(text)
        kp, _ = judge(cand["pre"], lambda a, i: value(a, as_oracle(states[i])), ref_pre)
        kq, first = judge(cand["post"], lambda a, i: value(a, pairs[i][2], pairs[i][1]), ref_post)
        stats["pre"][kp] += 1
        stats["post"][kq] += 1
        why = f" (перша розбіжність: {pairs[first][0]})" if first is not None else ""
        print(f"\nзерно {seed}: pre — {kp}; post — {kq}{why}")
        for k in ("pre", "post"):
            for e in cand[k]:
                print(f"   {k}: {' '.join(e.split())}")
    print("\nПідсумок:", {k: dict(v) for k, v in stats.items()})


main()

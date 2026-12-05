"""Підрозділ 7.3. Генерація перевірок з валідованої моделі аналізу (контракти v6, обмеження v7).

  python -I chapters/ch07/code/p73-uk/gen_checks.py <out_dir>

Створює в <out_dir>:
  cases.json             — тестові випадки трьох видів: «перехід» (кожен увімкнений виклик у кожному досяжному
                           стані → очікуваний новий стан), «відмова» (для кожної пари «операція, передумова» —
                           найкоротший шлях до стану, де хибна лише ця передумова), «порушення» (для кожного
                           інваріанта — знімок, що порушує лише його);
  order_lifecycle.feature — ті самі переходи й відмови як сценарії Gherkin українською (для рецензування й
                           подальшого перетворення на приймальні тести коду);
  test_generated.py      — виконуваний набір unittest, у якому оракулом є модель аналізу.
Також друкує прогалини: передумови без тесту відмови, інваріанти без негативного знімка.
"""
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model_validate as mv  # noqa: E402

mv.OCL, mv.CT = mv.VERSIONS["v7"]


def fmt_state(k):
    st, m, kr, ft, pays = k
    return (f"статус «{st}», оплата «{m}», курʼєр {'призначений' if kr else 'не призначений'}, "
            f"фактичний час {'зафіксовано' if ft else 'відсутній'}, платежі «{pays}»")


def args_txt(args):
    return ", ".join(f"{a} = {v if v != '' else '«»'}" for a, v in args.items() if a != "замовлення")


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    model, contracts, _ = mv.load()
    seen, edges, disabled, _ = mv.explore(model, contracts)
    cases = [{"вид": "перехід", "шлях": e["шлях"], "виклик": e["виклик"], "зі": list(e["зі"]),
              "очікування": {"стан": list(e["до"])}} for e in edges]
    best = {}
    for d in disabled:
        if len(d["хибні"]) != 1:
            continue
        key = (d["операція"], d["хибні"][0])
        if key not in best or len(d["шлях"]) < len(best[key]["шлях"]):
            best[key] = d
    for key in sorted(best):
        d = best[key]
        cases.append({"вид": "відмова", "шлях": d["шлях"], "виклик": d["виклик"], "зі": list(d["стан"]),
                      "очікування": {"відмова": key[1]}})
    sp = json.loads((mv.P73 / "space_v7.json").read_text(encoding="utf-8"))
    for inv in sp["інваріанти"]:
        hit = next((r for r in sp["простір"] + sp["збурення"] if r["порушено"] == [inv]), None)
        if hit:
            cases.append({"вид": "порушення", "знімок": {k: v for k, v in hit.items() if k != "порушено"},
                          "очікування": {"порушено": inv}})
    uncovered = [f"{c.name}.{pn}" for c in contracts if c.name != "оформитиЗамовлення" for pn, *_ in c.pre
                 if (c.name, pn) not in best]
    no_neg = [inv for inv in sp["інваріанти"]
              if not any(c["вид"] == "порушення" and c["очікування"]["порушено"] == inv for c in cases)]
    (out / "cases.json").write_text(json.dumps({"тести": cases, "передумови_без_тесту": uncovered,
                                                "інваріанти_без_негативного_знімка": no_neg},
                                               ensure_ascii=False, indent=1), encoding="utf-8")
    lines = ["# language: uk",
             "# Згенеровано gen_checks.py (підрозділ 7.3) з контрактів v6 і обмежень v7; не редагувати вручну.",
             "Функціонал: Життєвий цикл замовлення — перевірки, згенеровані з моделі аналізу", ""]
    n = 0
    for c in cases:
        if c["вид"] == "порушення":
            continue
        n += 1
        name, args = c["виклик"]
        at = args_txt(args)
        lines.append(f"  Сценарій: Т{n:03d} {name}" + (f" ({at})" if at else "")
                     + (" — відмова" if c["вид"] == "відмова" else ""))
        lines.append(f"    Дано замовлення, оформлене з оплатою «{c['шлях'][0][1]['спосібОплати']}»")
        for op, a in c["шлях"][1:]:
            t = args_txt(a)
            lines.append(f"    І виконано {op}" + (f" ({t})" if t else ""))
        lines.append(f"    І стан: {fmt_state(c['зі'])}")
        lines.append(f"    Коли виконується {name}" + (f" ({at})" if at else ""))
        if c["вид"] == "перехід":
            lines.append(f"    Тоді стан: {fmt_state(c['очікування']['стан'])}")
            lines.append("    І виконуються постумови, інваріанти й рамка операції")
        else:
            lines.append(f"    Тоді система відмовляє: хибна передумова {c['очікування']['відмова']}")
            lines.append("    І стан не змінюється")
        lines.append("")
    (out / "order_lifecycle.feature").write_text("\n".join(lines), encoding="utf-8")
    (out / "test_generated.py").write_text(TEMPLATE, encoding="utf-8")
    kinds = collections.Counter(c["вид"] for c in cases)
    print(f"Згенеровано тестів: {len(cases)} — " + ", ".join(f"{k} {v}" for k, v in kinds.items()))
    print(f"Сценаріїв Gherkin: {n}; рядків файлу .feature: {len(lines)}")
    print("Передумови без тесту відмови: " + (", ".join(uncovered) or "немає"))
    print("Інваріанти без негативного знімка: " + (", ".join(no_neg) or "немає"))


TEMPLATE = '''"""Згенеровано gen_checks.py (підрозділ 7.3); не редагувати вручну.
Модель аналізу як оракул: кожен тест відтворює шлях викликів від початкового знімка і перевіряє очікування —
новий абстрактний стан, відмову за передумовою або порушення інваріанта.
Запуск: python -I test_generated.py
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import model_validate as mv  # noqa: E402

mv.OCL, mv.CT = mv.VERSIONS["v7"]
MODEL, CONTRACTS, _ = mv.load()
CMAP = {c.name: c for c in CONTRACTS}
CASES = json.loads(Path(__file__).with_name("cases.json").read_text(encoding="utf-8"))["тести"]


def snapshot(k):
    if "статус" in k:
        return mv.order_snapshot(k["статус"], k["спосіб"], k["курʼєр"], k["фактичнийЧас"], k["платежі"],
                                 k["плановийЧас"])
    pert = mv.PERTURB[k["збурення"]]
    base, f = pert if isinstance(pert, tuple) else (mv.BASE, pert)
    return mv.order_snapshot(*base.values(), extra=f)


def make(c):
    def test(self):
        if c["вид"] == "порушення":
            self.assertEqual(sorted(mv.violations(MODEL, snapshot(c["знімок"]))), [c["очікування"]["порушено"]])
            return
        w = mv.replay(MODEL, CONTRACTS, c["шлях"])
        self.assertEqual(list(mv.abstract(w)), c["зі"])
        name, args = c["виклик"]
        failed, w2, notes = mv.step(w, CMAP[name], mv.deser(args))
        if c["вид"] == "відмова":
            self.assertEqual(failed, [c["очікування"]["відмова"]])
        else:
            self.assertEqual((failed, notes), ([], []))
            self.assertEqual(list(mv.abstract(w2)), c["очікування"]["стан"])
    return test


class Згенеровані(unittest.TestCase):
    pass


for i, c in enumerate(CASES, 1):
    setattr(Згенеровані, f"test_{i:03d}_{c['вид']}", make(c))

if __name__ == "__main__":
    unittest.main(verbosity=1)
'''

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1])

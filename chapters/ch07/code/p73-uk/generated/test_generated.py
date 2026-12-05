"""Згенеровано gen_checks.py (підрозділ 7.3); не редагувати вручну.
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

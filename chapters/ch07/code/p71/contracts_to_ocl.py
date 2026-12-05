"""Підрозділ 7.1. Пре- й постумови контрактів 6.2 як OCL-документ для перевірки типів.

  python -I chapters/ch07/code/p71/contracts_to_ocl.py <contracts.ct> <out.ocl> [--typed]

Без --typed вирази переносяться як є (тип Гроші трактується як Real, припущення НЗ-1).
З --typed застосовуються перетворення, потрібні для типу значення Гроші (табл. 7.6): звертання до .сума і
.валюта, означення сумаЗначення замість похідного атрибута, порівняння Гроші за значенням, а не за ідентичністю.
Кожну заміну друкує скрипт, щоб її можна було перевірити вручну.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
from ssd_check_uk import parse_contracts  # noqa: E402

TYPED = [
    (r"е\.товар\.ціна \* е\.кількість", "е.товар.ціна.сума * е.кількість"),
    (r">= продавець\.мінімальнаСума", ">= продавець.мінімальнаСума.сума"),
    (r"п\.ціна = п\.товар\.ціна", "(п.ціна.сума = п.товар.ціна.сума and п.ціна.валюта = п.товар.ціна.валюта)"),
    (r"collect\(п \| п\.сума\)", "collect(п | п.сума.сума)"),
    (r"п\.сума = замовлення\.сума", "п.сума.сума = замовлення.сумаЗначення"),
    (r"\) = замовлення\.сума$", ") = замовлення.сумаЗначення"),
    (r"^сума = замовлення\.сума$", "сума = замовлення.сумаЗначення"),
]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ct, out = sys.argv[1], sys.argv[2]
    typed = "--typed" in sys.argv
    _, contracts, _ = parse_contracts(ct)
    lines = ["-- Пре- й постумови системних операцій (контракти 6.2) як OCL 2.4" +
             (", тип Гроші — значення (версія 3)" if typed else ", Гроші як Real (версія 2, НЗ-1)"),
             "package доставка", ""]
    changes = 0
    for c in contracts:
        sig = ", ".join(f"{pn} : {('Sequence(ПозиціяКошика)' if 'Tuple' in pt else pt)}" for pn, pt in c.params)
        lines.append(f"context Система::{c.name}({sig}) : {c.rtype or 'OclVoid'}")
        for kind, lst in (("pre", c.pre), ("post", c.post)):
            for n, _, t, _ in lst:
                if typed:
                    for pat, rep in TYPED:
                        t2 = re.sub(pat, rep, t)
                        if t2 != t:
                            print(f"  {c.name} {n}: «{pat}» → «{rep}»")
                            changes += 1
                            t = t2
                lines.append(f"{kind} {n}: {t}")
        lines.append("")
    lines.append("endpackage")
    Path(out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Операцій {len(contracts)}, замін {changes} → {out}")


if __name__ == "__main__":
    main()

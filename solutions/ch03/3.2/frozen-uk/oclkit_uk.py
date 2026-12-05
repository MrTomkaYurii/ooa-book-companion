"""Спільна частина завдань 3.2: PlantUML → опис Ecore-моделі для OclTool.java і запуск сценаріїв OCL.

Імена ролей: у моделі предметної області кінці асоціацій безіменні, тож за правилом OCL роль — це назва
класу з малої літери. Документ delivery.ocl вживає «позиції», тому такі імена задаються в roles.json.
Типи даних: відповідність (наприклад, Гроші → Real) і додаткові атрибути (ДатаЧас.значення) — там само.
"""
import json
import sys
import tempfile
from pathlib import Path

ЗАМОРОЖЕНЕ = Path(__file__).resolve().parent  # копії для українського тексту (досліди з LLM)
ТУТ = ЗАМОРОЖЕНЕ.parent
КОРІНЬ = ТУТ.parents[2]
sys.path.insert(0, str(КОРІНЬ / "tools"))
sys.path.insert(0, str(ТУТ.parents[1] / "common"))
from javarun import run  # noqa: E402
from model_diff import bounds  # noqa: E402
from puml_convert import elements  # noqa: E402

DOMAIN = КОРІНЬ / "chapters/ch02/code/frozen-uk/domain_v2.puml"


def num(x):
    return -1 if x == float("inf") else x


def spec(puml, config=ЗАМОРОЖЕНЕ / "roles.json"):
    cfg = json.loads(Path(config).read_text(encoding="utf-8"))
    mapped = cfg.get("types", {})
    els = elements(puml)
    rows = [("C", e[1], "enum" if e[2] == "enum" else "class") for e in els if e[0] == "C" and e[1] not in mapped]
    rows += [("L", e[1], e[2]) for e in els if e[0] == "L"]
    rows += [("A", e[1], e[2], mapped.get(e[3], e[3]), e[4], e[5], e[6])
             for e in els if e[0] == "A" and e[1] not in mapped]
    rows += [("A", c, a, t, 1, 1, 0) for c, a, t in cfg.get("extra_attributes", [])]
    roles = cfg.get("roles", {})
    lower_first = lambda s: s[:1].lower() + s[1:]
    for e in els:
        if e[0] != "S":
            continue
        _, left, m1, arrow, m2, right, _name = e
        for src, dst, mult, comp in ((left, right, m2, arrow.startswith("*")), (right, left, m1, False)):
            lo, up = bounds(mult)
            rows.append(("R", src, roles.get(f"{src}.{dst}", lower_first(dst)), dst, lo, num(up), int(comp)))
    for c, op, params in cfg.get("operations", []):
        rows.append(("O", c, op, params))
    return "".join("\t".join(map(str, r)) + "\n" for r in rows)


def ocl(script_rows, puml=DOMAIN, config=ЗАМОРОЖЕНЕ / "roles.json"):
    """Виконує сценарій (список кортежів-команд) на моделі puml; повертає рядки виводу."""
    d = Path(tempfile.mkdtemp(prefix="oclkit_"))
    (d / "model.spec").write_text(spec(puml, config), encoding="utf-8")
    (d / "script.txt").write_text("".join("\t".join(map(str, r)) + "\n" for r in script_rows), encoding="utf-8")
    code, out, err = run([ЗАМОРОЖЕНЕ / "OclTool.java"], [d / "model.spec", d / "script.txt"])
    if code:
        sys.exit(out + err)
    return out.splitlines()


def order(name, positions, seller="піца", minimum=200):
    """Команди створення замовлення з позиціями [(кількість, ціна, товар)]."""
    rows = [("OBJ", name, "Замовлення"), ("SET", name, "номер", name), ("SET", name, "статус", "створено"),
            ("OBJ", f"{name}-{seller}", "Продавець"), ("SET", f"{name}-{seller}", "мінімальнаСума", minimum),
            ("SET", name, "продавець", f"{name}-{seller}"),
            # похідний /сума рушій сам не обчислює (немає правила derive) — задаємо значення, яке дало б виведення
            ("SET", name, "сума", sum(q * c for q, c, _g in positions))]
    for i, (qty, price, goods) in enumerate(positions, 1):
        p = f"{name}-п{i}"
        rows += [("OBJ", p, "ПозиціяЗамовлення"), ("SET", p, "кількість", qty), ("SET", p, "ціна", price)]
        if ("OBJ", f"товар:{goods}", "Товар") not in rows:
            rows += [("OBJ", f"товар:{goods}", "Товар"), ("SET", f"товар:{goods}", "назва", goods)]
        rows += [("SET", p, "товар", f"товар:{goods}"), ("ADD", name, "позиції", p)]
    return rows

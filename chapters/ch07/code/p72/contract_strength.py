"""Підрозділ 7.2. Аналіз сили контрактів мутаціями ефекту.

  python -I chapters/ch07/code/p72/contract_strength.py <contracts.ct> <delivery.ocl> [--json out.json]

Три оператори мутації ефекту: ВД — вилучення дії (для «якщо»/«для» — разом з вкладеними діями);
ЗН — заміна значення, що присвоюється, іншим значенням того самого типу; ДД — додаткова дія, що змінює те,
чого операція змінювати не повинна (перевіряє умови незмінності). Мутант перевіряється засобом ssd_check.py на тих самих шести сценаріях. Мутант «виявлено»,
якщо зʼявилося хоча б одне нове зауваження, і класифікується за правилами, що його виявили:
  СТ — статичні правила контракту (КО1–КО4, КО9),
  КО5 — постумова тієї самої операції,
  КО6 — інваріант або кратність після операції,
  КО7 — передумова наступного кроку сценарію,
  КО8 — автомат станів,
  КО10 — рамка операції («зміни:»), тобто зміна того, що операція змінювати не повинна.
Мутант, що «вижив», означає: жодна перевірка не помічає, що дія ефекту зникла, — контракт слабкий.
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
P72 = Path(__file__).resolve().parent
SM = ROOT / "chapters/ch05/code/p54-uk/order_states_v5.puml"
SSD = sorted((ROOT / "chapters/ch06/code/p62-uk").glob("ssd_uc*.puml"))
SCEN = sorted(P72.glob("с[0-9]_*.json"))
MODEL = P72 / "domain_v6.puml"
STATIC = {"КО1", "КО2", "КО3", "КО4", "КО9"}


def run(ct, ocl):
    with tempfile.TemporaryDirectory() as td:
        js = Path(td) / "s.json"
        subprocess.run([sys.executable, "-I", str(ROOT / "tools/ssd_check_uk.py"), "--model", str(MODEL), "--sm", str(SM),
                        "--ocl", str(ocl), "--contracts", str(ct), "--ssd", *map(str, SSD),
                        "--scenario", *map(str, SCEN), "--json", str(js)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=False)
        if not js.exists():
            return {("ЗБІЙ", "", 0, "")}
        d = json.loads(js.read_text(encoding="utf-8"))
    return {(f["правило"], f["файл"], f["рядок"], f["опис"]) for f in d["зауваження"]}


def effect_actions(lines):
    """Повертає [(операція, індекс_першого, індекс_останнього, текст)] для дій ефекту."""
    out, op, in_eff, base = [], None, False, 0
    for i, ln in enumerate(lines):
        m = re.match(r"операція\s+(\S+?)\(", ln)
        if m:
            op, in_eff = m.group(1), False
            continue
        if ln.strip() == "ефект:":
            in_eff, base = True, len(ln) - len(ln.lstrip()) + 2
            continue
        if in_eff:
            ind = len(ln) - len(ln.lstrip())
            if not ln.strip() or ind < base:
                in_eff = False
                continue
            j = i                       # дія разом з вкладеними (для «якщо» і «для»)
            while j + 1 < len(lines) and lines[j + 1].strip() and len(lines[j + 1]) - len(lines[j + 1].lstrip()) > ind:
                j += 1
            out.append((op, i, j, ln.strip()))
    return out


ENUM_NEXT = {"СтатусЗамовлення": ["створено", "оплачено", "готується", "готово", "переданоКурʼєру", "доставлено",
                                  "скасовано"],
             "ВидПлатежу": ["оплата", "повернення"], "СпосібОплати": ["картка", "готівка", "гаманець"]}


def value_mutants(text):
    """Оператор ЗН: заміна значення, що присвоюється, іншим значенням того самого типу (одна-дві заміни на дію)."""
    m = re.match(r"(встановити|звʼязати)\s+(\S+?)\.(\S+)\s*(:=|\+=)\s*(.+)$", text)
    if not m:
        return []
    kw, var, feat, op, v = m.groups()
    head = f"{kw} {var}.{feat} {op} "
    em = re.fullmatch(r"(\w+)::(\S+)", v)
    if em and em.group(1) in ENUM_NEXT:
        lits = ENUM_NEXT[em.group(1)]
        return [head + f"{em.group(1)}::{lits[(lits.index(em.group(2)) + 1) % len(lits)]}"]
    gm = re.fullmatch(r"гроші\((.+), (.+)\)", v)
    if gm:
        return [head + f"гроші({gm.group(1)}, 'EUR')", head + f"гроші({gm.group(1)} - 1, {gm.group(2)})"]
    table = {"тепер()": "черезХв(-120)", "черезХв(45)": "черезХв(-45)", "е.кількість": "е.кількість + 1",
             "е.товар.ціна": "гроші(е.товар.ціна.сума + 1, е.товар.ціна.валюта)", "адреса": "продавець.адреса",
             "спосібОплати": "СпосібОплати::гаманець"}
    if v in table:
        return [head + table[v]]
    if kw == "звʼязати" and op == ":=" and v in ("продавець", "курʼєр"):
        cls = {"продавець": "Продавець", "курʼєр": "Курʼєр"}[v]
        return [head + f"{cls}.allInstances()->any(х | х <> {v})"]
    return []


FRAME = [  # оператор ДД: додаткова дія поза змістом операції (перевірка умов незмінності, «рамки»)
    ("спосіб оплати", ["встановити замовлення.спосібОплати := СпосібОплати::гаманець"]),
    ("адреса доставки", ["нехай д0 := замовлення.доставка", "встановити д0.адреса := замовлення.продавець.адреса"]),
    ("кількість позиції", ["нехай п0 := замовлення.позиції->any(true)", "встановити п0.кількість := п0.кількість + 1"]),
    ("ціна в каталозі", ["нехай т0 := замовлення.позиції->any(true).товар",
                         "встановити т0.ціна := гроші(т0.ціна.сума + 10, т0.ціна.валюта)"]),
    ("номер замовлення", ["встановити замовлення.номер := 'З-9999'"]),
]


def mutants(lines):
    """[(оператор, операція, рядок, опис, рядки_мутанта)]"""
    out = []
    acts = effect_actions(lines)
    for op, a, b, text in acts:
        out.append(("ВД", op, a + 1, text, lines[:a] + lines[b + 1:]))
        ind = lines[a][:len(lines[a]) - len(lines[a].lstrip())]
        for mt in value_mutants(text):
            out.append(("ЗН", op, a + 1, f"{text} ⇒ {mt.split(' ', 2)[2]}", lines[:a] + [ind + mt] + lines[a + 1:]))
    ops = {}
    for op, a, b, text in acts:
        lo, hi = ops.get(op, (a, b))
        ops[op] = (min(lo, a), max(hi, b))
    for op, (lo, hi) in ops.items():
        sig = next(ln for ln in lines if ln.startswith(f"операція {op}("))
        var = "замовлення" if "замовлення :" in sig else "з"
        at = hi + 1 if not lines[hi].strip().startswith("результат") else hi
        for name, acts_ in FRAME:
            body = ["    " + x.replace("замовлення.", var + ".") for x in acts_]
            out.append(("ДД", op, at + 1, name, lines[:at] + body + lines[at:]))
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ct, ocl = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    lines = ct.read_text(encoding="utf-8").split("\n")
    base = run(ct, ocl)
    if base:
        print("Увага: вихідна версія має зауваження:", len(base))
    rows = []
    for kind, op, ln, text, mut in mutants(lines):
        with tempfile.TemporaryDirectory() as td:
            mp = Path(td) / ct.name
            mp.write_text("\n".join(mut), encoding="utf-8")
            new = run(mp, ocl) - base
        rules = sorted({r for (r, *_) in new})
        cats = sorted({("СТ" if r in STATIC else r) for r in rules})
        detail = sorted({d[:110] for (_, _, _, d) in new})
        rows.append({"оператор": kind, "операція": op, "рядок": ln, "мутація": text, "виявлено": cats or ["вижив"],
                     "правила": rules, "зауважень": len(new), "приклад": detail[:3]})
        print(f"{kind} {op:21} {ln:4} {text[:62]:62} → {', '.join(cats) or 'ВИЖИВ'} ({len(new)})")
    print()
    for kind in ("ВД", "ЗН", "ДД", None):
        rs = [r for r in rows if kind is None or r["оператор"] == kind]
        alive = [r for r in rs if r["виявлено"] == ["вижив"]]
        print(f"{kind or 'Разом'}: мутантів {len(rs)}, виявлено {len(rs) - len(alive)}, вижило {len(alive)} "
              f"(сила {100 * (len(rs) - len(alive)) / len(rs):.1f} %)")
    for c in ("СТ", "КО5", "КО6", "КО7", "КО8", "КО10"):
        n = sum(c in r["виявлено"] for r in rows)
        only = sum(r["виявлено"] == [c] for r in rows)
        print(f"  {c}: виявляє {n}, лише воно — {only}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(rows, ensure_ascii=False, indent=1),
                                                                 encoding="utf-8")


if __name__ == "__main__":
    main()

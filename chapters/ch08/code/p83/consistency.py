"""Підрозділ 8.3. Перевірка узгодженості моделі аналізу, проєкту і коду.

  python -I chapters/ch08/code/p83/consistency.py [code.py ...]   (типово — chapters/ch08/code/p82-uk/delivery.py)

Три рівні відповідності (імена моделі camelCase ↔ імена коду snake_case):
  М↔К  модель предметної області (domain_v6.puml, ролі contracts_v6.ct) ↔ класи й атрибути коду;
  П↔К  проєкт взаємодій (design_v2_grasp.grasp): кожне отримане повідомлення ↔ метод класу коду;
  С↔К  специфікація: імена передумов контрактів ↔ рядки коду; постумови й інваріанти ↔ checks.py.
Звіт: знайдено / відсутнє / зайве для кожного рівня; узгодженість = знайдено / (знайдено + відсутнє).
"""
import ast
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "chapters/ch08/code/p81-uk"))
sys.stdout.reconfigure(encoding="utf-8")
import grasp_check as gc  # noqa: E402

P82 = ROOT / "chapters/ch08/code/p82-uk"
DESIGN = ROOT / "chapters/ch08/code/p81-uk/design_v2_grasp.grasp"
OCL = "\n".join(re.sub(r"--.*", "", ln) for ln in
                (ROOT / "chapters/ch07/code/p73-uk/delivery_v7.ocl").read_text(encoding="utf-8").splitlines())
SKIP_ATTR = {"сума"}                                  # похідний атрибут — метод сума_значення()


def snake(name):
    s = re.sub(r"([a-zа-яіїєґʼ0-9])([A-ZА-ЯІЇЄҐ])", r"\1_\2", name)
    return s.lower()


def code_index(src):
    """Класи коду: {клас: {"attrs": set, "methods": set}} — атрибути з self.x = …, полів dataclass і параметрів."""
    tree = ast.parse(src)
    out = {}
    for c in tree.body:
        if not isinstance(c, ast.ClassDef):
            continue
        attrs, methods = set(), set()
        for n in c.body:
            if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
                attrs.add(n.target.id)
            if isinstance(n, ast.FunctionDef):
                methods.add(n.name)
                for x in ast.walk(n):
                    if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and x.value.id == "self" \
                            and isinstance(x.ctx, ast.Store):
                        attrs.add(x.attr)
        out[c.name] = {"attrs": attrs, "methods": methods}
    return out


def navigated():
    """Пари (клас, цільовий клас), між якими проєкт v2 надсилає повідомлення (навігованість асоціації)."""
    d = gc.Design(DESIGN)
    return {(s["from"], s["to"]) for st in d.ops.values() for s in st}


def level_model(idx):
    """Атрибути моделі — мають бути в коді; ролі — лише ті, що проходить проєкт (навігованість) або потрібні коду."""
    found, missing, unnavigated = [], [], []
    nav = navigated()
    for cls, attrs in gc.DOM["classes"].items():
        if cls in gc.DOM["datatypes"]:
            continue
        if cls not in idx:
            missing.append(f"клас {cls}")
            continue
        have = idx[cls]["attrs"]
        for a in sorted(x for x in attrs if x not in SKIP_ATTR):
            (found if snake(a) in have or a in have else missing).append(f"{cls}.{a}")
        for (c, r), (_, _, _, tgt) in sorted(gc.MODEL.roles.items()):
            if c != cls:
                continue
            if snake(r) in have or r in have:
                found.append(f"{cls}.{r}")
            elif (cls, tgt) in nav:
                missing.append(f"{cls}.{r} (роль)")
            else:
                unnavigated.append(f"{cls}.{r}")
    return found, missing, unnavigated


def level_design(idx):
    d = gc.Design(DESIGN)
    need = {}
    for op, steps in d.ops.items():
        for s in steps:
            if s["to"] == "Система" or "«create»" in s["msg"]:
                continue
            m = snake(re.sub(r"\(.*", "", s["msg"]).strip())
            need.setdefault(s["to"], set()).add(m)
    found, missing, extra = [], [], []
    for cls, ms in sorted(need.items()):
        have = idx.get(cls, {"methods": set()})["methods"]
        for m in sorted(ms):
            (found if m in have else missing).append(f"{cls}.{m}")
        if cls in idx:
            extra += [f"{cls}.{m}" for m in sorted(have - ms) if not m.startswith("_")]
    return found, missing, extra


def level_spec(code_src, checks_src):
    pres = sorted({n for c in gc.CONTRACTS for n, *_ in c.pre})
    posts = sorted({n for c in gc.CONTRACTS for n, *_ in c.post})
    invs = sorted(set(re.findall(r"inv\s+([^\W\d][\wʼ]*)\s*:", OCL)))
    found, missing = [], []
    for n in pres:
        (found if f'"{n}"' in code_src or f"'{n}'" in code_src else missing).append(f"pre {n}")
    for n in posts + invs:
        (found if f'"{n}"' in checks_src or f"'{n}'" in checks_src else missing).append(n)
    return found, missing


def report(path):
    src = Path(path).read_text(encoding="utf-8")
    checks_src = (P82 / "checks.py").read_text(encoding="utf-8")
    idx = code_index(src)
    mf, mm, mu = level_model(idx)
    df, dm, de = level_design(idx)
    sf, sm = level_spec(src, checks_src)
    res = {"файл": str(Path(path).name),
           "М↔К": {"знайдено": len(mf), "відсутнє": mm, "кінці без навігації": mu},
           "П↔К": {"знайдено": len(df), "відсутнє": dm, "зайве": de},
           "С↔К": {"знайдено": len(sf), "відсутнє": sm}}
    print(f"=== {Path(path).name}")
    for lvl, f, m in (("М↔К модель ↔ код", mf, mm), ("П↔К проєкт ↔ код", df, dm), ("С↔К специфікація ↔ код", sf, sm)):
        print(f"  {lvl}: знайдено {len(f)}, відсутнє {len(m)} — узгодженість {100 * len(f) / max(1, len(f) + len(m)):.1f} %")
        for x in m[:12]:
            print(f"      відсутнє: {x}")
    print(f"  кінців асоціацій без навігації (рішення проєкту): {len(mu)} ({', '.join(mu)})")
    print(f"  методів коду поза проєктом: {len(de)}" + (f" ({', '.join(de[:8])}{'…' if len(de) > 8 else ''})" if de else ""))
    return res


def main():
    files = sys.argv[1:] or [str(P82 / "delivery.py")]
    out = [report(f) for f in files]
    (HERE / "consistency.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

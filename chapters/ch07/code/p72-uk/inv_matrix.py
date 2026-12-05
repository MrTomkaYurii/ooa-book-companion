"""Підрозділ 7.2. Матриця збереження інваріантів «операція × інваріант».

  python -I chapters/ch07/code/p72/inv_matrix.py <domain.puml> <contracts.ct> <delivery.ocl> [--json out.json]

Інваріант I зачіпає операцію O (зобовʼязання «O зберігає I»), якщо рамка O («зміни:») містить
  * властивість Клас.ф, яку I читає (навігацією чи через означення def), або
  * клас X, екземпляри якого O створює, а I має контекст X або читає властивість класу X чи роль, що веде до X.
Решта пар не потребує перевірки: операція не змінює нічого, від чого залежить інваріант (принцип рамки).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
from ssd_check_uk import Model, load_ocl, parse_contracts, parse_domain  # noqa: E402
from ocl_mini_uk import names_in  # noqa: E402


def reads(model, cls, ast):
    """Множина «Клас.властивість», які читає вираз. Тип кожного підвиразу виводиться з моделі,
    тому однакові імена властивостей різних класів (Платіж.сума і Гроші.сума) не змішуються."""
    out = set()

    def typ(c, n):
        a = model.attrs(c).get(n)
        if a:
            return a["type"]
        r = model.roles.get((c, n))
        return r[3] if r else None

    def walk(node, env):
        if not isinstance(node, tuple):
            return None
        k = node[0]
        if k == "var":
            return env.get(node[1])
        if k == "nav":
            c = walk(node[1], env)
            n = node[2]
            if c is None:
                return None
            if (c, n) in model.defs:
                walk(model.derive[(c, n)], {"self": c})
                return None
            if typ(c, n):
                out.add(f"{c}.{n}")
            return typ(c, n)
        if k == "call" and node[2] == "allInstances" and node[1][0] == "var":
            return node[1][1]
        if k == "iter":
            c = walk(node[1], env)
            walk(node[4], {**env, (node[3] or "self"): c})
            return c if node[2] in ("select", "reject", "sortedBy", "any") else None
        for x in node[1:]:
            if isinstance(x, tuple):
                walk(x, env)
            elif isinstance(x, list):
                for y in x:
                    walk(y, env)
        return None

    walk(ast, {"self": cls})
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    dom = parse_domain(sys.argv[1])
    roles, contracts, _ = parse_contracts(sys.argv[2])
    model = Model(dom, roles)
    load_ocl(sys.argv[3], model)
    invs = [(cls, name, reads(model, cls, ast)) for cls, name, ast, _ in model.invs if cls not in dom["datatypes"]]
    target = {f"{c}.{r}": t for (c, r), (_, _, _, t) in model.roles.items()}
    ops = [c for c in contracts if c.changes and c.changes != "немає"]
    rows, total = [], 0
    for c in ops:
        frame = {s.strip() for s in c.changes.split(",")}
        created = {f for f in frame if "." not in f}
        row = []
        for cls, name, rd in invs:
            hit = sorted(frame & rd)
            for x in created:
                if cls == x or any(f.startswith(x + ".") for f in rd) or any(target.get(f) == x for f in rd):
                    hit.append(f"+{x}")
            row.append(hit)
            total += bool(hit)
        rows.append((c.name, row))
    short = [n.split("_")[0] for _, n, _ in invs]
    print("операція".ljust(22), " ".join(s.rjust(3) for s in short), " Σ")
    for op, row in rows:
        print(op.ljust(22), " ".join(("■" if h else "·").rjust(3) for h in row), f"{sum(bool(h) for h in row):2}")
    print("Σ".ljust(22), " ".join(str(sum(bool(r[i]) for _, r in rows)).rjust(3) for i in range(len(invs))))
    n = len(ops) * len(invs)
    print(f"\nОперацій з рамкою: {len(ops)}; інваріантів: {len(invs)}; пар: {n}; зобовʼязань: {total} "
          f"({100 * total / n:.1f} %); не потребують перевірки: {n - total}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(
            {"інваріанти": [n for _, n, _ in invs], "контексти": [c for c, _, _ in invs],
             "операції": [op for op, _ in rows], "матриця": [row for _, row in rows]}, ensure_ascii=False, indent=1),
            encoding="utf-8")


if __name__ == "__main__":
    main()

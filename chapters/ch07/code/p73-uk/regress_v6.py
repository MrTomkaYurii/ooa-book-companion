"""Підрозділ 7.3. Згенеровані тести (з моделі v7/контрактів v6) на попередній версії моделі (обмеження v6, контракти v5).

  python -I chapters/ch07/code/p73-uk/regress_v6.py
Показує, які згенеровані тести «падають» на попередній версії, тобто які зміни поведінки внесла валідація.
"""
import collections
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model_validate as mv  # noqa: E402

mv.OCL, mv.CT = mv.VERSIONS["v6"]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    model, contracts, _ = mv.load()
    cmap = {c.name: c for c in contracts}
    cases = json.loads((HERE / "generated/cases.json").read_text(encoding="utf-8"))["тести"]
    fails = collections.Counter()
    detail = []
    for c in cases:
        if c["вид"] == "порушення":
            k = c["знімок"]
            snap = (mv.order_snapshot(k["статус"], k["спосіб"], k["курʼєр"], k["фактичнийЧас"], k["платежі"],
                                      k["плановийЧас"]) if "статус" in k else None)
            if snap is None:
                pert = mv.PERTURB[k["збурення"]]
                base, f = pert if isinstance(pert, tuple) else (mv.BASE, pert)
                snap = mv.order_snapshot(*base.values(), extra=f)
            got = sorted(mv.violations(model, snap))
            ok = got == [c["очікування"]["порушено"]]
            if not ok:
                fails["порушення"] += 1
                detail.append(f"порушення {c['очікування']['порушено']}: на v6 порушено {got or 'нічого'}")
            continue
        w = mv.replay(model, contracts, c["шлях"])
        name, args = c["виклик"]
        failed, w2, notes = mv.step(w, cmap[name], mv.deser(args))
        if c["вид"] == "відмова":
            ok = failed == [c["очікування"]["відмова"]]
        else:
            ok = not failed and not notes and list(mv.abstract(w2)) == c["очікування"]["стан"]
        if not ok:
            fails[c["вид"]] += 1
            detail.append(f"{c['вид']} {name} у стані {c['зі'][0]}: очікувалось {c['очікування']}, "
                          f"на v6 хибні {failed or '—'}")
    kinds = collections.Counter(c["вид"] for c in cases)
    print("Згенеровані тести (v7) на попередній версії моделі (обмеження v6, контракти v5):")
    for k, n in kinds.items():
        print(f"  {k}: {n - fails[k]} з {n} проходять, {fails[k]} не проходять")
    print("\nТести, що не проходять:")
    for d in detail:
        print("  " + d)


if __name__ == "__main__":
    main()

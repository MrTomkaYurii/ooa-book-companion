"""Підрозділ 7.3. Здатність згенерованих перевірок виявляти вади реалізації.

  python -I chapters/ch07/code/p73-uk/gen_eval.py [--json out.json]

«Реалізацію» моделює ефект контракту. Мутанти ефекту (оператори ВД, ЗН, ДД підрозділу 7.2) застосовано до
контрактів v6; для кожного мутанта виконано згенеровані тести переходів і відмов (generated/cases.json) двома
оракулами:
  А — лише очікуваний абстрактний стан і відмова (те, що записано в сценаріях Gherkin);
  Б — А плюс твердження, згенеровані з контрактів і обмежень: постумови, інваріанти, кратності, рамка
      (перевірка контрактів під час виконання).
Мутант виявлено, якщо хоча б один тест не пройшов.
"""
import collections
import copy
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "p72-uk"))
import model_validate as mv  # noqa: E402
from contract_strength import mutants  # noqa: E402
from ssd_check_uk import World, parse_contracts  # noqa: E402

mv.OCL, mv.CT = mv.VERSIONS["v7"]


def run_cases(model, contracts, cases, strict):
    cmap = {c.name: c for c in contracts}
    for c in cases:
        try:
            w = World(model, copy.deepcopy(mv.SNAP0), mv.CLOCK0, 5)
            calls = c["шлях"] + [c["виклик"]]
            for i, (name, args) in enumerate(calls):
                last = i == len(calls) - 1
                if i == 0:
                    args = {"клієнт": "@к1", "продавець": "@пр1",
                            "позиції": [{"товар": mv.Ref("т1"), "кількість": 1}, {"товар": mv.Ref("т2"), "кількість": 1}],
                            "адреса": {"місто": "Київ", "вулиця": "Січових Стрільців", "будинок": "21"}, **args}
                if last and list(mv.abstract(w)) != c["зі"]:
                    return False                  # шлях привів не в той стан
                failed, w2, notes = mv.step(w, cmap[name], mv.deser(args))
                if last and c["вид"] == "відмова":
                    return_ok = failed == [c["очікування"]["відмова"]]
                    if not return_ok:
                        return False
                    break
                if failed or w2 is None or (strict and notes):
                    return False
                if i == 0:
                    oid = next(o for o in w2.objs if w2.objs[o]["cls"] == "Замовлення")
                    if oid != "з1":
                        w2.objs["з1"] = w2.objs.pop(oid)
                        w2.links = {(j, "з1" if a == oid else a, "з1" if b == oid else b) for (j, a, b) in w2.links}
                w = w2
                if last and list(mv.abstract(w)) != c["очікування"]["стан"]:
                    return False
        except Exception:                       # збій виконання ефекту — теж виявлення
            return False
    return True


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    model, _, _ = mv.load()
    cases = [c for c in json.loads((HERE / "generated/cases.json").read_text(encoding="utf-8"))["тести"]
             if c["вид"] != "порушення"]
    lines = mv.CT.read_text(encoding="utf-8").split("\n")
    rows = []
    for kind, op, ln, text, mut in mutants(lines):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "m.ct"
            p.write_text("\n".join(mut), encoding="utf-8")
            try:
                _, contracts, _ = parse_contracts(str(p))
            except SystemExit:
                rows.append({"оператор": kind, "операція": op, "мутація": text, "А": True, "Б": True})
                continue
        a = not run_cases(model, contracts, cases, strict=False)
        b = a or not run_cases(model, contracts, cases, strict=True)
        rows.append({"оператор": kind, "операція": op, "мутація": text, "А": a, "Б": b})
    print(f"Тестів (переходи й відмови): {len(cases)}; мутантів: {len(rows)}")
    for kind in ("ВД", "ЗН", "ДД", None):
        rs = [r for r in rows if kind is None or r["оператор"] == kind]
        na, nb = sum(r["А"] for r in rs), sum(r["Б"] for r in rs)
        print(f"  {kind or 'Разом'}: мутантів {len(rs)}; оракул А виявляє {na} ({100 * na / len(rs):.1f} %); "
              f"оракул Б — {nb} ({100 * nb / len(rs):.1f} %)")
    print("\nНе виявлені оракулом А (групи):")
    grp = collections.Counter((r["оператор"], r["мутація"].split(" ⇒ ")[0][:60] if r["оператор"] != "ДД"
                               else r["мутація"]) for r in rows if not r["А"])
    for (k, m), n in sorted(grp.items()):
        print(f"  {k} {m}: {n}")
    print("\nНе виявлені й оракулом Б:")
    for r in rows:
        if not r["Б"]:
            print(f"  {r['оператор']} {r['операція']}: {r['мутація']}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(rows, ensure_ascii=False, indent=1),
                                                                 encoding="utf-8")


if __name__ == "__main__":
    main()

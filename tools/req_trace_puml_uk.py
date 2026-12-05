"""Граф трасування «вимога зацікавленої сторони → системна вимога → елементи моделей ООА» у PlantUML (підрозділ 4.1).

  python tools/req_trace_puml.py <requirements.json> <out.puml> [ВЗС-ідентифікатори через кому]
Без третього аргументу будує граф для всіх вимог; з ним — фрагмент для вказаних вимог зацікавлених сторін.
"""
import json
import sys
from pathlib import Path

KIND = {"uc": "прецедент", "клас": "клас", "атрибут": "атрибут", "стан": "стан", "перехід": "перехід",
        "подія": "подія", "ocl": "OCL", "c4": "C4", "adr": "ADR"}


def alias(s):
    return "n" + str(abs(hash(s)) % 10 ** 9)


def main():
    spec = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    only = set(sys.argv[3].split(",")) if len(sys.argv) > 3 else None
    szs = [s for s in spec["вимоги_зацікавлених_сторін"] if not only or s["id"] in only]
    ids = {s["id"] for s in szs}
    reqs = [r for r in spec["системні_вимоги"] if r.get("батьківська") in ids]
    out = ["@startuml " + Path(sys.argv[2]).stem, "skinparam monochrome true", "skinparam shadowing false",
           'skinparam defaultFontName "Arial"', "skinparam defaultFontSize 12", "skinparam nodesep 12",
           "skinparam ranksep 70", "left to right direction", "hide empty members", "hide circle"]
    for s in szs:
        st = spec["зацікавлені_сторони"][s["джерело"]]
        out.append(f'rectangle "{s["id"]}\\n({st})" as {alias(s["id"])}')
    elems = {}
    for r in reqs:
        out.append(f'rectangle "{r["id"]}\\n{r["тип"]}" as {alias(r["id"])}')
        for ref in r.get("трасування", []):
            elems.setdefault(ref, None)
    for ref in elems:
        k, _, n = ref.partition(":")
        out.append(f'card "«{KIND.get(k, k)}»\\n{n}" as {alias(ref)}')
    for r in reqs:
        out.append(f'{alias(r["батьківська"])} --> {alias(r["id"])}')
        for ref in r.get("трасування", []):
            out.append(f'{alias(r["id"])} ..> {alias(ref)}')
    out.append("@enduml")
    Path(sys.argv[2]).write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"вимог ЗС {len(szs)}, системних {len(reqs)}, елементів моделей {len(elems)}, "
          f"зв'язків трасування {sum(len(r.get('трасування', [])) for r in reqs)}")


if __name__ == "__main__":
    main()

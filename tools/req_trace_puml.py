"""Traceability graph "stakeholder requirement → system requirement → OOA model elements" in PlantUML (section 4.1).

  python tools/req_trace_puml.py <requirements.json> <out.puml> [StR identifiers, comma separated]
Without the third argument the graph covers all requirements; with it, the fragment for the given stakeholder requirements.
"""
import json
import sys
from pathlib import Path

KIND = {"uc": "use case", "class": "class", "attribute": "attribute", "state": "state", "transition": "transition",
        "event": "event", "ocl": "OCL", "c4": "C4", "adr": "ADR"}


def alias(s):
    return "n" + str(abs(hash(s)) % 10 ** 9)


def main():
    spec = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    only = set(sys.argv[3].split(",")) if len(sys.argv) > 3 else None
    szs = [s for s in spec["stakeholder_requirements"] if not only or s["id"] in only]
    ids = {s["id"] for s in szs}
    reqs = [r for r in spec["system_requirements"] if r.get("parent") in ids]
    out = ["@startuml " + Path(sys.argv[2]).stem, "skinparam monochrome true", "skinparam shadowing false",
           'skinparam defaultFontName "Arial"', "skinparam defaultFontSize 12", "skinparam nodesep 12",
           "skinparam ranksep 70", "left to right direction", "hide empty members", "hide circle"]
    for s in szs:
        st = spec["stakeholders"][s["source"]]
        out.append(f'rectangle "{s["id"]}\\n({st})" as {alias(s["id"])}')
    elems = {}
    for r in reqs:
        out.append(f'rectangle "{r["id"]}\\n{r["type"]}" as {alias(r["id"])}')
        for ref in r.get("trace", []):
            elems.setdefault(ref, None)
    for ref in elems:
        k, _, n = ref.partition(":")
        out.append(f'card "«{KIND.get(k, k)}»\\n{n}" as {alias(ref)}')
    for r in reqs:
        out.append(f'{alias(r["parent"])} --> {alias(r["id"])}')
        for ref in r.get("trace", []):
            out.append(f'{alias(r["id"])} ..> {alias(ref)}')
    out.append("@enduml")
    Path(sys.argv[2]).write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"stakeholder requirements {len(szs)}, system {len(reqs)}, model elements {len(elems)}, "
          f"trace links {sum(len(r.get('trace', [])) for r in reqs)}")


if __name__ == "__main__":
    main()

"""Checks an architecture description against ISO/IEC/IEEE 42010:2022 concepts and the C4 model (section 3.4).

  python tools/ad_check.py <ad.json>

Checks: (1) every stakeholder has concerns, every concern is framed by a viewpoint;
(2) every viewpoint has model kinds and at least one view; every view conforms to a viewpoint and has models;
(3) concerns framed only by viewpoints without views (gaps in the description);
(4) correspondences between views (rules C1–C3 of the case); (5) architecture decision records (ADR):
mandatory sections, status, references to elements that exist in the views.
"""
import json
import re
import sys
from pathlib import Path

C4 = re.compile(r'^\s*(Person|Person_Ext|System|System_Ext|Container|ContainerDb|ContainerQueue|Container_Ext|'
                r'Component|ComponentDb|Container_Boundary|System_Boundary)\(\s*(\w+)\s*,\s*"([^"]+)"(?:\s*,\s*"([^"]*)")?')
REL = re.compile(r'^\s*Rel\w*\(\s*(\w+)\s*,\s*(\w+)')


def c4_elements(path):
    els, rels = {}, []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = C4.match(line)
        if m:
            els[m.group(2)] = {"kind": m.group(1), "name": m.group(3), "tech": m.group(4) or ""}
        r = REL.match(line)
        if r:
            rels.append((r.group(1), r.group(2)))
    return els, rels


def ok(flag, text, problems):
    print(f"   [{'yes' if flag else 'NO '}] {text}")
    if not flag:
        problems.append(text)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ad_path = Path(sys.argv[1])
    base = ad_path.parent
    ad = json.loads(ad_path.read_text(encoding="utf-8"))
    problems = []
    print(f"Architecture description: {ad['entity_of_interest']}")

    print("1. Stakeholders and concerns")
    covered = {c for vp in ad["viewpoints"].values() for c in vp["concerns"]}
    for st, cs in ad["stakeholders"].items():
        ok(bool(cs), f"{st}: concerns {len(cs)}", problems)
    unc = [c for c in ad["concerns"] if c not in covered]
    ok(not unc, f"concerns {len(ad['concerns'])}; not framed by viewpoints: {', '.join(unc) or 'none'}", problems)

    print("2. Viewpoints and views")
    vp_with_views = {v["viewpoint"] for v in ad["views"].values()}
    for name, vp in ad["viewpoints"].items():
        ok(bool(vp["model_kinds"]) and name in vp_with_views,
           f"viewpoint \"{name}\": model kinds {len(vp['model_kinds'])}; "
           f"views {sum(1 for v in ad['views'].values() if v['viewpoint'] == name)}", problems)
    all_els, model_els = {}, {}
    for vname, v in ad["views"].items():
        exists = all((base / m).exists() for m in v["models"])
        ok(v["viewpoint"] in ad["viewpoints"] and exists, f"view \"{vname}\" → \"{v['viewpoint']}\", models {len(v['models'])}",
           problems)
        for m in v["models"]:
            if m.startswith("c4_"):
                els, rels = c4_elements(base / m)
                model_els[m] = els
                all_els.update({e["name"]: e for e in els.values()})
                dangling = [r for r in rels if r[0] not in els or r[1] not in els]
                ok(not dangling, f"   {m}: elements {len(els)}, relations {len(rels)}, "
                                 f"relations with unknown elements {len(dangling)}", problems)

    print("3. Gaps in the description")
    gap = sorted({c for name, vp in ad["viewpoints"].items() if name not in vp_with_views for c in vp["concerns"]}
                 - {c for name, vp in ad["viewpoints"].items() if name in vp_with_views for c in vp["concerns"]})
    ok(not gap, f"concerns framed only by viewpoints without views: {', '.join(gap) or 'none'}"
       + (" (" + "; ".join(ad['concerns'][c] for c in gap) + ")" if gap else ""), problems)

    print("4. Correspondences between views")
    cont = model_els.get("c4_container.puml", {})
    cont_names = {e["name"] for e in cont.values()}
    for corr in ad["correspondences"]:
        src = (base / corr["source"]).read_text(encoding="utf-8")
        if corr["name"].startswith("C1"):
            ctx = re.findall(r'component\s+"([^"]+)"', src)
            miss = [c for c in ctx if f"{c} service" not in cont_names]
            ok(not miss, f"{corr['name']}: contexts {len(ctx)}, without a service: {', '.join(miss) or 'none'}", problems)
        elif corr["name"].startswith("C2"):
            comp = model_els.get("c4_component.puml", {})
            ext = [e["name"] for e in comp.values() if e["kind"].startswith("Container") and e["kind"] != "Container_Boundary"]
            miss = [n for n in ext if n not in cont_names]
            ok(not miss, f"{corr['name']}: external containers {len(ext)}, missing at level 2: "
                         f"{', '.join(miss) or 'none'}", problems)
        elif corr["name"].startswith("C3"):
            tgt = (base / corr["target"]).read_text(encoding="utf-8")
            design = re.findall(r'^\s*class\s+(\S+)\s+<<(control|repository)>>', tgt, flags=re.M)
            comp_names = {e["name"] for e in model_els.get("c4_component.puml", {}).values()}
            repl = corr.get("replacements", {})
            miss = [f"{n} «{s}»" for n, s in design if repl.get(n, n) not in comp_names]
            ok(not miss, f"{corr['name']}: «control»/«repository» design classes {len(design)}, "
                         f"without a component: {', '.join(miss) or 'none'}"
                         + (f"; replacements {repl} ({corr.get('rationale')})" if repl else ""), problems)

    print("5. Architecture decision records (ADR)")
    names = set(all_els) | {"OrderStateMachine"}
    for f in sorted((base / ad["decisions"]).glob("*.md")):
        t = f.read_text(encoding="utf-8")
        sections = all(f"## {s}" in t for s in ("Context", "Decision", "Consequences"))
        status = re.search(r"^Status:\s*(\S+)", t, flags=re.M)
        refs = [x.strip() for x in (re.search(r"^Elements:\s*(.+)$", t, flags=re.M) or [None, ""])[1].split(",") if x.strip()]
        unknown = [r for r in refs if r not in names]
        ok(sections and status and not unknown,
           f"{f.stem[:4]}: status \"{status.group(1) if status else '?'}\", sections {'complete' if sections else 'INCOMPLETE'}, "
           f"elements {len(refs)}, unknown {len(unknown)}{': ' + ', '.join(unknown) if unknown else ''}", problems)
    print(f"Total: checks with nonconformities {len(problems)}")


if __name__ == "__main__":
    main()

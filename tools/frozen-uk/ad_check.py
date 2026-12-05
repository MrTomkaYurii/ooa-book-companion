"""Перевірка опису архітектури за поняттями ISO/IEC/IEEE 42010:2022 і моделлю C4 (підрозділ 3.4).

  python tools/ad_check.py <ad.json>

Перевіряє: (1) кожна зацікавлена сторона має інтереси, кожен інтерес охоплено точкою зору;
(2) кожна точка зору має види моделей і принаймні один вид; кожен вид відповідає точці зору й має моделі;
(3) інтереси, охоплені лише точками зору без видів (прогалини опису);
(4) відповідності між видами (правила В1–В3 для кейсу); (5) записи архітектурних рішень (ADR):
обов'язкові розділи, статус, посилання на елементи, що існують у видах.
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
    print(f"   [{'так' if flag else 'НІ '}] {text}")
    if not flag:
        problems.append(text)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ad_path = Path(sys.argv[1])
    base = ad_path.parent
    ad = json.loads(ad_path.read_text(encoding="utf-8"))
    problems = []
    print(f"Опис архітектури: {ad['предмет_опису']}")

    print("1. Зацікавлені сторони й інтереси")
    covered = {c for vp in ad["точки_зору"].values() for c in vp["інтереси"]}
    for st, cs in ad["зацікавлені_сторони"].items():
        ok(bool(cs), f"{st}: інтересів {len(cs)}", problems)
    unc = [c for c in ad["інтереси"] if c not in covered]
    ok(not unc, f"інтересів {len(ad['інтереси'])}; не охоплено точками зору: {', '.join(unc) or 'немає'}", problems)

    print("2. Точки зору й види")
    vp_with_views = {v["точка_зору"] for v in ad["види"].values()}
    for name, vp in ad["точки_зору"].items():
        ok(bool(vp["види_моделей"]) and name in vp_with_views,
           f"точка зору «{name}»: видів моделей {len(vp['види_моделей'])}; "
           f"видів {sum(1 for v in ad['види'].values() if v['точка_зору'] == name)}", problems)
    all_els, model_els = {}, {}
    for vname, v in ad["види"].items():
        exists = all((base / m).exists() for m in v["моделі"])
        ok(v["точка_зору"] in ad["точки_зору"] and exists, f"вид «{vname}» → «{v['точка_зору']}», моделей {len(v['моделі'])}",
           problems)
        for m in v["моделі"]:
            if m.startswith("c4_"):
                els, rels = c4_elements(base / m)
                model_els[m] = els
                all_els.update({e["name"]: e for e in els.values()})
                dangling = [r for r in rels if r[0] not in els or r[1] not in els]
                ok(not dangling, f"   {m}: елементів {len(els)}, зв'язків {len(rels)}, "
                                 f"зв'язків з невідомими елементами {len(dangling)}", problems)

    print("3. Прогалини опису")
    gap = sorted({c for name, vp in ad["точки_зору"].items() if name not in vp_with_views for c in vp["інтереси"]}
                 - {c for name, vp in ad["точки_зору"].items() if name in vp_with_views for c in vp["інтереси"]})
    ok(not gap, f"інтереси, охоплені лише точками зору без видів: {', '.join(gap) or 'немає'}"
       + (" (" + "; ".join(ad['інтереси'][c] for c in gap) + ")" if gap else ""), problems)

    print("4. Відповідності між видами")
    cont = model_els.get("c4_container.puml", {})
    cont_names = {e["name"] for e in cont.values()}
    for corr in ad["відповідності"]:
        src = (base / corr["джерело"]).read_text(encoding="utf-8")
        if corr["назва"].startswith("В1"):
            ctx = re.findall(r'component\s+"([^"]+)"', src)
            miss = [c for c in ctx if f"Сервіс «{c}»" not in cont_names]
            ok(not miss, f"{corr['назва']}: контекстів {len(ctx)}, без сервісу: {', '.join(miss) or 'немає'}", problems)
        elif corr["назва"].startswith("В2"):
            comp = model_els.get("c4_component.puml", {})
            ext = [e["name"] for e in comp.values() if e["kind"].startswith("Container") and e["kind"] != "Container_Boundary"]
            miss = [n for n in ext if n not in cont_names]
            ok(not miss, f"{corr['назва']}: зовнішніх контейнерів {len(ext)}, відсутніх на рівні 2: "
                         f"{', '.join(miss) or 'немає'}", problems)
        elif corr["назва"].startswith("В3"):
            tgt = (base / corr["ціль"]).read_text(encoding="utf-8")
            design = re.findall(r'^\s*class\s+(\S+)\s+<<(control|repository)>>', tgt, flags=re.M)
            comp_names = {e["name"] for e in model_els.get("c4_component.puml", {}).values()}
            repl = corr.get("заміни", {})
            miss = [f"{n} «{s}»" for n, s in design if repl.get(n, n) not in comp_names]
            ok(not miss, f"{corr['назва']}: проєктних класів «control»/«repository» {len(design)}, "
                         f"без компонента: {', '.join(miss) or 'немає'}"
                         + (f"; заміни {repl} ({corr.get('обґрунтування')})" if repl else ""), problems)

    print("5. Записи архітектурних рішень (ADR)")
    names = set(all_els) | {"АвтоматЗамовлення"}
    for f in sorted((base / ad["рішення"]).glob("*.md")):
        t = f.read_text(encoding="utf-8")
        sections = all(f"## {s}" in t for s in ("Контекст", "Рішення", "Наслідки"))
        status = re.search(r"^Статус:\s*(\S+)", t, flags=re.M)
        refs = [x.strip() for x in (re.search(r"^Елементи:\s*(.+)$", t, flags=re.M) or [None, ""])[1].split(",") if x.strip()]
        unknown = [r for r in refs if r not in names]
        ok(sections and status and not unknown,
           f"{f.stem[:4]}: статус «{status.group(1) if status else '?'}», розділи {'повні' if sections else 'НЕПОВНІ'}, "
           f"елементів {len(refs)}, невідомих {len(unknown)}{': ' + ', '.join(unknown) if unknown else ''}", problems)
    print(f"Підсумок: перевірок з невідповідностями {len(problems)}")


if __name__ == "__main__":
    main()

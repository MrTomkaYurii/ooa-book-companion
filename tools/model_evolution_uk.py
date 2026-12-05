"""Еволюція моделі предметної області: перевірка узгодженості між моделями і порівняння версій (підрозділ 5.4).

  python tools/model_evolution.py check --domain d.puml --sm automaton.puml [--context Замовлення]
                                        [--ocl f.ocl] [--req requirements.json] [--glossary g.csv]
                                        [--accepted журнал.txt] [--summary out.json]
  python tools/model_evolution.py diff <old_domain.puml> <new_domain.puml> [--sm-old a.puml --sm-new b.puml]
                                        [--summary out.json]

Правила узгодженості (коди Н — табл. 5.36):
  Н1 — літерали перелічення статусу контекстного класу збігаються зі станами автомата (в обидва боки);
  Н2 — OCL: класи й атрибути контекстів існують, тип атрибута в OCL збігається з типом у моделі,
       літерали «Перелічення::літерал» існують;
  Н3 — посилання трасування вимог (клас:, атрибут:, стан:, подія:, перехід:, ocl:) ведуть до наявних елементів;
  Н4 — посилання глосарію (поле елемент_моделі) ведуть до наявних елементів;
  Н5 — ідентифікатори сторожових умов автомата — атрибути контекстного класу або літерали перелічень;
  Н6 — типи атрибутів визначені в моделі (клас, тип даних, перелічення) або є примітивами UML;
  Н7 — назва атрибута не збігається з назвою стану автомата (омонім у межах одного поняття).
Журнал неузгодженостей (--accepted): рядки-фрагменти повідомлень, які свідомо прийнято (стратегія «терпіти»);
такі зауваження показуються окремо й не враховуються в підсумку.
Порівняння версій класифікує зміни за впливом на дані й код: сумісна / міграція / несумісна (табл. 5.35).
"""
import csv
import json
import re
import sys
from pathlib import Path

W = r"[А-ЯІЇЄҐа-яіїєґʼ'A-Za-z_][А-ЯІЇЄҐа-яіїєґʼ'A-Za-z_0-9]*"
PRIM = {"String", "Integer", "Boolean", "Real", "UnlimitedNatural"}


def parse_domain(path):
    m = {"classes": {}, "enums": {}, "datatypes": set(), "assocs": []}
    cur, kind = None, None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        s = line.strip()
        h = re.match(r"(abstract\s+)?(class|enum)\s+(" + W + r")\s*(<<(\w+)>>)?\s*\{", s)
        if h:
            cur = h.group(3)
            if h.group(2) == "enum":
                kind = "enum"
                m["enums"][cur] = []
            else:
                kind = "class"
                m["classes"][cur] = {}
                if h.group(5) == "dataType":
                    m["datatypes"].add(cur)
            continue
        if s == "}":
            cur = None
            continue
        if cur and kind == "enum" and re.fullmatch(W, s):
            m["enums"][cur].append(s)
        elif cur and kind == "class":
            a = re.match(r"(/?)(" + W + r")\s*:\s*(" + W + r")\s*(\[[^\]]+\])?", s)
            if a:
                m["classes"][cur][a.group(2)] = {"type": a.group(3), "mult": (a.group(4) or "[1]").strip("[]"),
                                                 "derived": bool(a.group(1))}
        r = re.match(r"(" + W + r')\s+"([^"]+)"\s+(\*?--|--\*?|-->|o--)\s+"([^"]+)"\s+(' + W + r")\s*(?::\s*(.+))?", s)
        if r:
            m["assocs"].append({"a": r.group(1), "ma": r.group(2), "kind": r.group(3), "mb": r.group(4),
                                "b": r.group(5), "name": (r.group(6) or "").strip(" <>")})
    return m


def parse_sm(path):
    sm = {"states": set(), "events": set(), "transitions": []}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        s = line.strip()
        st = re.match(r"state\s+(" + W + r")", s)
        if st:
            sm["states"].add(st.group(1))
        t = re.match(r"(\S+)\s*-->\s*(\S+)\s*(?::\s*(.*))?$", s)
        if not t:
            continue
        src, dst, lab = t.group(1), t.group(2), (t.group(3) or "").strip()
        for x in (src, dst):
            if x != "[*]":
                sm["states"].add(x)
        ev = re.match(r"([^\[/]*)", lab).group(1).strip()
        guard = (re.search(r"\[([^\]]*)\]", lab) or [None, ""])[1]
        eff = lab.split("/", 1)[1].strip() if "/" in lab else ""
        if ev and not ev.startswith("after"):
            sm["events"].add(ev)
        sm["transitions"].append({"src": src, "dst": dst, "event": ev, "guard": guard, "effect": eff})
    return sm


def parse_ocl(path):
    txt = Path(path).read_text(encoding="utf-8")
    ctx = []
    for c in re.finditer(r"context\s+(" + W + r")(?:::(" + W + r")(\([^)]*\))?\s*(?::\s*(" + W + r"))?)?", txt):
        ctx.append({"cls": c.group(1), "feat": c.group(2), "op": bool(c.group(3)), "type": c.group(4)})
    invs = re.findall(r"inv\s+(" + W + r")\s*:", txt)
    lits = re.findall(r"(" + W + r")::(" + W + r")", txt)
    return ctx, invs, lits


def resolver(dom, sm, invs):
    def ok(ref):
        k, _, v = ref.partition(":")
        v = v.strip()
        if k == "клас":
            return v in dom["classes"] or v in dom["enums"]
        if k == "атрибут":
            c, _, a = v.partition(".")
            return a in dom["classes"].get(c, {})
        if k == "стан":
            return v in sm["states"]
        if k == "подія":
            return v in sm["events"]
        if k == "перехід":
            s, _, d = v.partition("->")
            return any(t["src"] == s and t["dst"] == d for t in sm["transitions"])
        if k == "ocl":
            return v in invs
        return None  # інші види посилань (uc:, c4:, adr:) не перевіряються
    return ok


def check(a):
    dom, sm = parse_domain(a["--domain"]), parse_sm(a["--sm"])
    ctx_cls = a.get("--context", "Замовлення")
    issues = []

    def bad(code, msg):
        issues.append((code, msg))

    status = [at["type"] for n, at in dom["classes"].get(ctx_cls, {}).items() if at["type"] in dom["enums"]
              and n == "статус"]
    if status:
        lits = set(dom["enums"][status[0]])
        for s in sorted(sm["states"] - lits):
            bad("Н1", f"стан автомата «{s}» відсутній серед літералів {status[0]}")
        for s in sorted(lits - sm["states"]):
            bad("Н1", f"літерал {status[0]}::{s} не є станом автомата")
    invs = []
    if a.get("--ocl"):
        ctx, invs, lits = parse_ocl(a["--ocl"])
        for c in ctx:
            if c["cls"] not in dom["classes"]:
                bad("Н2", f"OCL: контекст {c['cls']} — класу немає в моделі")
            elif c["feat"] and not c["op"]:
                at = dom["classes"][c["cls"]].get(c["feat"])
                if not at:
                    bad("Н2", f"OCL: атрибута {c['cls']}::{c['feat']} немає в моделі")
                elif c["type"] and c["type"] != at["type"]:
                    bad("Н2", f"OCL: тип {c['cls']}::{c['feat']} — {c['type']} в OCL, {at['type']} у моделі")
        for e, l in set(lits):
            if e in dom["enums"] and l not in dom["enums"][e]:
                bad("Н2", f"OCL: літерала {e}::{l} немає в переліченні")
    ok = resolver(dom, sm, invs)
    if a.get("--req"):
        req = json.loads(Path(a["--req"]).read_text(encoding="utf-8"))
        for r in req["вимоги_зацікавлених_сторін"] + req["системні_вимоги"]:
            for t in r.get("трасування", []):
                if ok(t) is False:
                    bad("Н3", f"{r['id']}: посилання «{t}» не веде до елемента моделі")
    if a.get("--glossary"):
        for r in csv.DictReader(open(a["--glossary"], encoding="utf-8"), delimiter=";"):
            for t in filter(None, (x.strip() for x in r["елемент_моделі"].split(","))):
                if ok(t) is False:
                    bad("Н4", f"термін «{r['термін']}»: посилання «{t}» не веде до елемента моделі")
    attrs = dom["classes"].get(ctx_cls, {})
    all_lits = {l for ls in dom["enums"].values() for l in ls}
    for t in sm["transitions"]:
        for ident in re.findall(W, t["guard"]):
            if ident not in attrs and ident not in all_lits and ident not in ("and", "or", "not", "null", "true",
                                                                               "false", "self"):
                bad("Н5", f"перехід {t['src']}->{t['dst']}: «{ident}» у сторожовій умові не є атрибутом "
                          f"{ctx_cls} чи літералом")
    known = set(dom["classes"]) | set(dom["enums"]) | PRIM
    for c, ats in dom["classes"].items():
        for n, at in ats.items():
            if at["type"] not in known:
                bad("Н6", f"{c}.{n}: тип {at['type']} не визначено")
    for n in attrs:
        if n in sm["states"]:
            bad("Н7", f"атрибут {ctx_cls}.{n} має ту саму назву, що й стан автомата «{n}»")
    print(f"Модель: {Path(a['--domain']).name}; автомат: {Path(a['--sm']).name}; класів {len(dom['classes'])}, "
          f"станів {len(sm['states'])}, переходів {len(sm['transitions'])}")
    acc = []
    if a.get("--accepted"):
        acc = [x.strip() for x in Path(a["--accepted"]).read_text(encoding="utf-8").splitlines()
               if x.strip() and not x.startswith("#")]
    stats, n_acc = {}, 0
    for code in [f"Н{k}" for k in range(1, 8)]:
        rs = [m for c, m in issues if c == code and not any(x in m for x in acc)]
        ra = [m for c, m in issues if c == code and any(x in m for x in acc)]
        n_acc += len(ra)
        stats[code] = len(rs)
        print(f"[{'так' if not rs else 'НІ '}] {code}: зауважень {len(rs)}" + (f" (прийнято {len(ra)})" if ra else ""))
        for m in rs:
            print(f"      {m}")
        for m in ra:
            print(f"      [прийнято, журнал неузгодженостей] {m}")
    print(f"Підсумок: зауважень {len(issues) - n_acc}; прийнятих неузгодженостей {n_acc}")
    if a.get("--summary"):
        Path(a["--summary"]).write_text(json.dumps(stats, ensure_ascii=False), encoding="utf-8")


IMPACT = {"сумісна": 0, "міграція": 1, "несумісна": 2}


def diff(old_p, new_p, a):
    o, n = parse_domain(old_p), parse_domain(new_p)
    ch = []

    def add(kind, what, impact, note=""):
        ch.append((kind, what, impact, note))

    for c in sorted(set(n["classes"]) - set(o["classes"])):
        add("додано " + ("тип даних" if c in n["datatypes"] else "клас"), c, "сумісна")
    for c in sorted(set(o["classes"]) - set(n["classes"])):
        add("вилучено клас", c, "несумісна", "втрата даних")
    removed = [(c, at, v) for c in o["classes"] if c in n["classes"] for at, v in o["classes"][c].items()
               if at not in n["classes"][c]]
    added = [(c, at, v) for c in n["classes"] if c in o["classes"] for at, v in n["classes"][c].items()
             if at not in o["classes"][c]]
    used = set()
    for rc, ra, rv in removed:
        same = [x for x in added if x[0] == rc and x[2]["type"] == rv["type"] and (x[0], x[1]) not in used]
        moved = [x for x in added if x[0] != rc and x[2]["type"] == rv["type"] and (x[0], x[1]) not in used and
                 (ra.lower() in x[1].lower() or x[1].lower() in ra.lower())]
        if same:
            used.add((same[0][0], same[0][1]))
            add("перейменовано атрибут", f"{rc}.{ra} → {same[0][1]}", "міграція", "перейменування стовпця й коду")
        elif moved:
            used.add((moved[0][0], moved[0][1]))
            add("переміщено атрибут", f"{rc}.{ra} → {moved[0][0]}.{moved[0][1]}", "міграція",
                "перенесення значень між таблицями")
        else:
            add("вилучено атрибут", f"{rc}.{ra}", "несумісна", "втрата даних")
    for c, at, v in added:
        if (c, at) in used:
            continue
        opt = v["mult"].startswith("0") or v["derived"]
        add("додано атрибут", f"{c}.{at} : {v['type']} [{v['mult']}]", "сумісна" if opt else "міграція",
            "" if opt else "потрібне значення для наявних обʼєктів")
    for c in o["classes"]:
        for at, v in o["classes"][c].items():
            nv = n["classes"].get(c, {}).get(at)
            if nv and nv["type"] != v["type"]:
                add("змінено тип", f"{c}.{at}: {v['type']} → {nv['type']}", "міграція", "перетворення значень")
            if nv and nv["mult"] != v["mult"]:
                narrower = v["mult"].startswith("0") and not nv["mult"].startswith("0")
                add("змінено кратність", f"{c}.{at}: [{v['mult']}] → [{nv['mult']}]",
                    "міграція" if narrower else "сумісна")
    for e in sorted(set(o["enums"]) | set(n["enums"])):
        ol, nl = o["enums"].get(e, []), n["enums"].get(e, [])
        for l in nl:
            if l not in ol:
                add("додано літерал", f"{e}::{l}", "сумісна", "перевірити вичерпні розгалуження в коді")
        for l in ol:
            if l not in nl:
                add("вилучено літерал", f"{e}::{l}", "несумісна", "наявні значення втрачають сенс")
    ka = {(x["a"], x["b"], x["name"]): x for x in o["assocs"]}
    kb = {(x["a"], x["b"], x["name"]): x for x in n["assocs"]}
    for k in kb.keys() - ka.keys():
        add("додано асоціацію", f"{k[0]} — {k[1]} ({k[2]})", "сумісна")
    for k in ka.keys() - kb.keys():
        add("вилучено асоціацію", f"{k[0]} — {k[1]} ({k[2]})", "несумісна")
    for k in ka.keys() & kb.keys():
        if (ka[k]["ma"], ka[k]["mb"]) != (kb[k]["ma"], kb[k]["mb"]):
            add("змінено кратність асоціації", f"{k[0]} — {k[1]}", "міграція")
    if a.get("--sm-old") and a.get("--sm-new"):
        so, sn = parse_sm(a["--sm-old"]), parse_sm(a["--sm-new"])
        key = lambda t: (t["src"], t["dst"], t["event"], t["guard"], t["effect"])  # noqa: E731
        to, tn = {key(t) for t in so["transitions"]}, {key(t) for t in sn["transitions"]}
        only_o, only_n = sorted(to - tn), sorted(tn - to)

        def lab(t):
            return f"{t[0]}->{t[1]} : {t[2]}" + (f" [{t[3]}]" if t[3] else "") + (f" / {t[4]}" if t[4] else "")
        for t in only_n:
            same = [x for x in only_o if x[:3] == t[:3]]
            if same:
                add("автомат: змінено перехід", lab(t), "сумісна",
                    f"було «{lab(same[0])}»; зміна поведінки — перевірити сценарії")
            elif any(x[:2] == t[:2] for x in to):
                add("автомат: додано перехід", lab(t), "сумісна")
            else:
                add("автомат: додано перехід", lab(t), "сумісна", "новий шлях між станами")
        for t in only_o:
            if not any(x[:3] == t[:3] for x in only_n):
                add("автомат: вилучено перехід", lab(t), "міграція", "обʼєкти, що чекають на цей перехід")
    print(f"Порівняння: {Path(old_p).name} → {Path(new_p).name}; змін {len(ch)}")
    for k, w, imp, note in sorted(ch, key=lambda x: (-IMPACT[x[2]], x[0])):
        print(f"  [{imp:9}] {k}: {w}" + (f" — {note}" if note else ""))
    cnt = {i: sum(1 for x in ch if x[2] == i) for i in IMPACT}
    print("Підсумок: " + ", ".join(f"{k} {v}" for k, v in cnt.items()))
    if a.get("--summary"):
        Path(a["--summary"]).write_text(json.dumps(cnt, ensure_ascii=False), encoding="utf-8")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    mode, rest = sys.argv[1], sys.argv[2:]
    pos = [x for i, x in enumerate(rest) if not x.startswith("--") and (i == 0 or not rest[i - 1].startswith("--"))]
    opts = {rest[i]: rest[i + 1] for i in range(len(rest) - 1) if rest[i].startswith("--")}
    if mode == "check":
        check(opts)
    else:
        diff(pos[0], pos[1], opts)


if __name__ == "__main__":
    main()

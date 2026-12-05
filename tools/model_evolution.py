"""Evolution of the domain model: consistency check between models and comparison of versions (section 5.4).

  python tools/model_evolution.py check --domain d.puml --sm machine.puml [--context Order]
                                        [--ocl f.ocl] [--req requirements.json] [--glossary g.csv]
                                        [--accepted log.txt] [--summary out.json]
  python tools/model_evolution.py diff <old_domain.puml> <new_domain.puml> [--sm-old a.puml --sm-new b.puml]
                                        [--summary out.json]

Consistency rules (codes C — table 5.36):
  C1 — literals of the status enumeration of the context class match the states of the machine (both ways);
  C2 — OCL: classes and attributes of contexts exist, the attribute type in OCL matches the model,
       literals "Enumeration::literal" exist;
  C3 — tracing references of requirements (class:, attribute:, state:, event:, transition:, ocl:) lead to elements;
  C4 — glossary references (field model_element) lead to existing elements;
  C5 — identifiers in guards of the machine are attributes of the context class or enumeration literals;
  C6 — attribute types are defined in the model (class, data type, enumeration) or are UML primitives;
  C7 — an attribute name does not coincide with a state name (homonym within one concept).
The log of accepted inconsistencies (--accepted): message fragments deliberately tolerated; such findings are shown
separately and are not counted in the summary.
The comparison of versions classifies changes by impact on data and code: compatible / migration / incompatible.
"""
import csv
import json
import re
import sys
from pathlib import Path

W = r"[A-Za-z_'][A-Za-z_'0-9]*"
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
        if k == "class":
            return v in dom["classes"] or v in dom["enums"]
        if k == "attribute":
            c, _, a = v.partition(".")
            return a in dom["classes"].get(c, {})
        if k == "state":
            return v in sm["states"]
        if k == "event":
            return v in sm["events"]
        if k == "transition":
            s, _, d = v.partition("->")
            return any(t["src"] == s and t["dst"] == d for t in sm["transitions"])
        if k == "ocl":
            return v in invs
        return None  # other reference kinds (uc:, c4:, adr:) are not checked
    return ok


def check(a):
    dom, sm = parse_domain(a["--domain"]), parse_sm(a["--sm"])
    ctx_cls = a.get("--context", "Order")
    issues = []

    def bad(code, msg):
        issues.append((code, msg))

    status = [at["type"] for n, at in dom["classes"].get(ctx_cls, {}).items() if at["type"] in dom["enums"]
              and n == "status"]
    if status:
        lits = set(dom["enums"][status[0]])
        for s in sorted(sm["states"] - lits):
            bad("C1", f"machine state \"{s}\" is absent from the literals of {status[0]}")
        for s in sorted(lits - sm["states"]):
            bad("C1", f"literal {status[0]}::{s} is not a state of the machine")
    invs = []
    if a.get("--ocl"):
        ctx, invs, lits = parse_ocl(a["--ocl"])
        for c in ctx:
            if c["cls"] not in dom["classes"]:
                bad("C2", f"OCL: context {c['cls']} — no such class in the model")
            elif c["feat"] and not c["op"]:
                at = dom["classes"][c["cls"]].get(c["feat"])
                if not at:
                    bad("C2", f"OCL: attribute {c['cls']}::{c['feat']} is not in the model")
                elif c["type"] and c["type"] != at["type"]:
                    bad("C2", f"OCL: the type of {c['cls']}::{c['feat']} is {c['type']} in OCL, {at['type']} in the model")
        for e, l in set(lits):
            if e in dom["enums"] and l not in dom["enums"][e]:
                bad("C2", f"OCL: literal {e}::{l} is not in the enumeration")
    ok = resolver(dom, sm, invs)
    if a.get("--req"):
        req = json.loads(Path(a["--req"]).read_text(encoding="utf-8"))
        for r in req["stakeholder_requirements"] + req["system_requirements"]:
            for t in r.get("trace", []):
                if ok(t) is False:
                    bad("C3", f"{r['id']}: reference \"{t}\" does not lead to a model element")
    if a.get("--glossary"):
        for r in csv.DictReader(open(a["--glossary"], encoding="utf-8"), delimiter=";"):
            for t in filter(None, (x.strip() for x in r["model_element"].split(","))):
                if ok(t) is False:
                    bad("C4", f"term \"{r['term']}\": reference \"{t}\" does not lead to a model element")
    attrs = dom["classes"].get(ctx_cls, {})
    all_lits = {l for ls in dom["enums"].values() for l in ls}
    for t in sm["transitions"]:
        for ident in re.findall(W, t["guard"]):
            if ident not in attrs and ident not in all_lits and ident not in ("and", "or", "not", "null", "true",
                                                                               "false", "self"):
                bad("C5", f"transition {t['src']}->{t['dst']}: \"{ident}\" in the guard is not an attribute of "
                          f"{ctx_cls} or a literal")
    known = set(dom["classes"]) | set(dom["enums"]) | PRIM
    for c, ats in dom["classes"].items():
        for n, at in ats.items():
            if at["type"] not in known:
                bad("C6", f"{c}.{n}: type {at['type']} is not defined")
    for n in attrs:
        if n in sm["states"]:
            bad("C7", f"attribute {ctx_cls}.{n} has the same name as the machine state \"{n}\"")
    print(f"Model: {Path(a['--domain']).name}; state machine: {Path(a['--sm']).name}; classes {len(dom['classes'])}, "
          f"states {len(sm['states'])}, transitions {len(sm['transitions'])}")
    acc = []
    if a.get("--accepted"):
        acc = [x.strip() for x in Path(a["--accepted"]).read_text(encoding="utf-8").splitlines()
               if x.strip() and not x.startswith("#")]
    stats, n_acc = {}, 0
    for code in [f"C{k}" for k in range(1, 8)]:
        rs = [m for c, m in issues if c == code and not any(x in m for x in acc)]
        ra = [m for c, m in issues if c == code and any(x in m for x in acc)]
        n_acc += len(ra)
        stats[code] = len(rs)
        print(f"[{'yes' if not rs else 'NO '}] {code}: findings {len(rs)}" + (f" (accepted {len(ra)})" if ra else ""))
        for m in rs:
            print(f"      {m}")
        for m in ra:
            print(f"      [accepted, inconsistency log] {m}")
    print(f"Summary: findings {len(issues) - n_acc}; accepted inconsistencies {n_acc}")
    if a.get("--summary"):
        Path(a["--summary"]).write_text(json.dumps(stats, ensure_ascii=False), encoding="utf-8")


IMPACT = {"compatible": 0, "migration": 1, "incompatible": 2}


def diff(old_p, new_p, a):
    o, n = parse_domain(old_p), parse_domain(new_p)
    ch = []

    def add(kind, what, impact, note=""):
        ch.append((kind, what, impact, note))

    for c in sorted(set(n["classes"]) - set(o["classes"])):
        add(("data type" if c in n["datatypes"] else "class") + " added", c, "compatible")
    for c in sorted(set(o["classes"]) - set(n["classes"])):
        add("class removed", c, "incompatible", "data loss")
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
            add("attribute renamed", f"{rc}.{ra} → {same[0][1]}", "migration", "rename the column and the code")
        elif moved:
            used.add((moved[0][0], moved[0][1]))
            add("attribute moved", f"{rc}.{ra} → {moved[0][0]}.{moved[0][1]}", "migration",
                "move values between tables")
        else:
            add("attribute removed", f"{rc}.{ra}", "incompatible", "data loss")
    for c, at, v in added:
        if (c, at) in used:
            continue
        opt = v["mult"].startswith("0") or v["derived"]
        add("attribute added", f"{c}.{at} : {v['type']} [{v['mult']}]", "compatible" if opt else "migration",
            "" if opt else "a value is needed for existing objects")
    for c in o["classes"]:
        for at, v in o["classes"][c].items():
            nv = n["classes"].get(c, {}).get(at)
            if nv and nv["type"] != v["type"]:
                add("type changed", f"{c}.{at}: {v['type']} → {nv['type']}", "migration", "convert the values")
            if nv and nv["mult"] != v["mult"]:
                narrower = v["mult"].startswith("0") and not nv["mult"].startswith("0")
                add("multiplicity changed", f"{c}.{at}: [{v['mult']}] → [{nv['mult']}]",
                    "migration" if narrower else "compatible")
    for e in sorted(set(o["enums"]) | set(n["enums"])):
        ol, nl = o["enums"].get(e, []), n["enums"].get(e, [])
        for l in nl:
            if l not in ol:
                add("literal added", f"{e}::{l}", "compatible", "check exhaustive branches in the code")
        for l in ol:
            if l not in nl:
                add("literal removed", f"{e}::{l}", "incompatible", "existing values lose their meaning")
    ka = {(x["a"], x["b"], x["name"]): x for x in o["assocs"]}
    kb = {(x["a"], x["b"], x["name"]): x for x in n["assocs"]}
    for k in kb.keys() - ka.keys():
        add("association added", f"{k[0]} — {k[1]} ({k[2]})", "compatible")
    for k in ka.keys() - kb.keys():
        add("association removed", f"{k[0]} — {k[1]} ({k[2]})", "incompatible")
    for k in ka.keys() & kb.keys():
        if (ka[k]["ma"], ka[k]["mb"]) != (kb[k]["ma"], kb[k]["mb"]):
            add("association multiplicity changed", f"{k[0]} — {k[1]}", "migration")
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
                add("state machine: transition changed", lab(t), "compatible",
                    f"was \"{lab(same[0])}\"; behavior changed — check the scenarios")
            elif any(x[:2] == t[:2] for x in to):
                add("state machine: transition added", lab(t), "compatible")
            else:
                add("state machine: transition added", lab(t), "compatible", "a new path between states")
        for t in only_o:
            if not any(x[:3] == t[:3] for x in only_n):
                add("state machine: transition removed", lab(t), "migration", "objects waiting for this transition")
    print(f"Comparison: {Path(old_p).name} → {Path(new_p).name}; changes {len(ch)}")
    for k, w, imp, note in sorted(ch, key=lambda x: (-IMPACT[x[2]], x[0])):
        print(f"  [{imp:12}] {k}: {w}" + (f" — {note}" if note else ""))
    cnt = {i: sum(1 for x in ch if x[2] == i) for i in IMPACT}
    print("Summary: " + ", ".join(f"{k} {v}" for k, v in cnt.items()))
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

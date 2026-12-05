"""Pragmatic check of a use case model (section 4.2).

  python tools/uc_check.py <requirements.json> <diagram.puml>... [--summary <out.json>]

The metamodel validator (UseCaseModel.java) checks correctness against UML 2.5.1; this tool checks
pragmatics — whether the model is useful as a requirements model. Defect codes UR1–UR10 follow table 4.24:
 UR1 use case name is not "verb + object";          UR2 CRUD use cases or "Manage …";
 UR3 interface step or technical action;           UR4 use case without an actor, not included or extending;
 UR5 actor without use cases or linked to an actor; UR6 the system itself as an actor;
 UR7 functional decomposition (include chain) or include cycle;
 UR8 extend without a condition or without an extension point in the base use case;
 UR9 use case without an identifier or requirements; requirements referring to a missing use case;
 UR10 actor is neither a stakeholder nor an external system of the architecture description.
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ACTOR = re.compile(r'^\s*actor\s+"([^"]+)"\s+as\s+(\S+)')
UC = re.compile(r'^\s*usecase\s+"([^"]+)"\s+as\s+(\S+)')
SUBJ = re.compile(r'^\s*rectangle\s+"([^"]+)"\s*\{')
ASSOC = re.compile(r'^\s*(\S+)\s+--\s+(\S+)\s*$')
INCL = re.compile(r'^\s*(\S+)\s+\.\.>\s+(\S+)\s*:\s*<<include>>')
EXT = re.compile(r'^\s*(\S+)\s+\.\.>\s+(\S+)\s*:\s*<<extend>>(?:\\n\[(.+)\])?')
CRUD = {"create", "add", "edit", "change", "update", "delete", "view"}
UI = re.compile(r"\b(?:click|press|enter|button\w*|screen\w*|form|log\s?in|log\s?out|sign\s?in|"
                r"register|menu)\b|save to|database", re.I)
NOUNS = {"merchant", "customer", "courier", "order", "payment", "compensation", "notification", "user", "delivery"}
SYSTEM = re.compile(r"^(system|platform|server|database)$", re.I)


def clean(s):
    return s.replace("\\n", " ").strip()


def parse(files):
    m = {"subject": None, "actors": {}, "cases": {}, "eps": defaultdict(list), "assoc": [], "incl": [], "ext": []}
    for f in files:
        for line in Path(f).read_text(encoding="utf-8").splitlines():
            if (g := SUBJ.match(line)) and not m["subject"]:
                m["subject"] = g.group(1)
            elif g := ACTOR.match(line):
                m["actors"][g.group(2)] = clean(g.group(1))
            elif g := UC.match(line):
                parts = g.group(1).split("\\n--\\n")
                m["cases"][g.group(2)] = clean(parts[0])
                if len(parts) > 1:
                    m["eps"][g.group(2)] += [e for e in parts[1].split("\\n") if e and not e.startswith("extension points")]
            elif g := INCL.match(line):
                m["incl"].append((g.group(1), g.group(2)))
            elif g := EXT.match(line):
                m["ext"].append((g.group(1), g.group(2), g.group(3)))
            elif g := ASSOC.match(line):
                m["assoc"].append((g.group(1), g.group(2)))
    return m


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = [a for a in sys.argv[1:]]
    summary = None
    if "--summary" in args:
        i = args.index("--summary")
        summary = args[i + 1]
        del args[i:i + 2]
    spec = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    m = parse(args[1:])
    actors, cases = m["actors"], m["cases"]
    issues, stats = [], Counter()

    def bad(code, text):
        issues.append((code, text))
        stats[code] += 1

    print(f"Use case model: subject \"{m['subject']}\"; actors {len(actors)}, use cases {len(cases)}, "
          f"associations {len(m['assoc'])}, include {len(m['incl'])}, extend {len(m['ext'])}")
    ucid = {a: (re.match(r"(UC\d+)\s+(.*)", n).groups() if re.match(r"UC\d+\s", n) else (None, n))
            for a, n in cases.items()}
    # UR1, UR3
    for a, (i, name) in ucid.items():
        words = name.split()
        if words[0].lower() in NOUNS or len(words) < 2:
            bad("UR1", f"\"{name}\": the name is not of the form \"verb + object\"")
        if UI.search(name):
            bad("UR3", f"\"{name}\": an interface step or technical action, not an actor's goal")
    # UR2
    by_obj = defaultdict(list)
    for a, (i, name) in ucid.items():
        w = name.split()
        if w[0].lower() in CRUD:
            by_obj[w[-1].lower()].append(name)
        if w[0].lower() == "manage":
            bad("UR2", f"\"{name}\": the generic name \"Manage …\" hides separate goals")
    for obj, names in by_obj.items():
        if len(names) >= 2:
            bad("UR2", "CRUD use cases over one object: " + ", ".join(f"\"{n}\"" for n in names))
    # associations
    linked_uc = {x for p in m["assoc"] for x in p if x in cases}
    actor_uc = defaultdict(set)
    for x, y in m["assoc"]:
        if x in actors and y in actors:
            bad("UR5", f"association between actors \"{actors[x]}\" and \"{actors[y]}\"")
        for p, q in ((x, y), (y, x)):
            if p in actors and q in cases:
                actor_uc[p].add(q)
    for a, n in actors.items():
        if not actor_uc[a]:
            bad("UR5", f"actor \"{n}\" is not linked to any use case")
        if SYSTEM.match(n) or n == m["subject"]:
            bad("UR6", f"actor \"{n}\" is the system itself (the subject), not an external role")
    targets = {b for _, b in m["incl"]} | {a for a, _, _ in m["ext"]}
    for a, n in cases.items():
        if a not in linked_uc and a not in targets:
            bad("UR4", f"\"{n}\": a use case with no actor, neither included nor extending")
    # UR7
    inc = defaultdict(set)
    for a, b in m["incl"]:
        inc[a].add(b)
    for a in list(inc):
        for b in inc[a]:
            if inc.get(b):
                for c in inc[b]:
                    bad("UR7", f"include chain \"{cases[a]}\" → \"{cases[b]}\" → \"{cases[c]}\": functional decomposition")
    seen = set()

    def reach(s, path):
        for t in inc.get(s, ()):
            if t in path:
                key = frozenset(path)
                if key not in seen:
                    seen.add(key)
                    bad("UR7", "include cycle: " + " → ".join(cases[p] for p in path + [t]))
            else:
                reach(t, path + [t])
    for s in list(inc):
        reach(s, [s])
    # UR8
    for a, b, cond in m["ext"]:
        if not cond:
            bad("UR8", f"extend \"{cases[a]}\" → \"{cases[b]}\" without a condition")
        if not m["eps"].get(b):
            bad("UR8", f"the base use case \"{cases[b]}\" has no extension points")
    # UR9
    refs = defaultdict(set)
    for r in spec["system_requirements"]:
        for t in r.get("trace", []):
            if t.startswith("uc:"):
                refs[t[3:]].add(r["id"])
    ids = {i for i, _ in ucid.values() if i}
    for a, (i, name) in ucid.items():
        if not i:
            bad("UR9", f"\"{name}\": use case without an identifier; requirements cannot refer to it")
        elif not refs.get(i):
            bad("UR9", f"{i} \"{name}\": no system requirement refers to the use case")
    for i in sorted(set(refs) - ids, key=lambda s: int(s[2:])):
        bad("UR9", f"requirements {', '.join(sorted(refs[i]))} refer to {i}, which is not in the model")
    # UR10
    allowed = {v.split(" (")[0] for v in spec["stakeholders"].values()}
    ext_sys = set()
    for p in spec["models"]["c4"]:
        txt = (Path(args[0]).parent / p).read_text(encoding="utf-8")
        ext_sys |= set(re.findall(r'System_Ext\(\s*\w+\s*,\s*"([^"]+)"', txt))
    for a, n in actors.items():
        if n not in allowed and n not in ext_sys and not SYSTEM.match(n):
            bad("UR10", f"actor \"{n}\" is neither a stakeholder nor an external system of the architecture description")

    for code in [f"UR{k}" for k in range(1, 11)]:
        rows = [t for c, t in issues if c == code]
        print(f"[{'yes' if not rows else 'NO '}] {code}: findings {len(rows)}")
        for t in rows:
            print(f"      {t}")
    print(f"Summary: findings {sum(stats.values())}; use cases with requirements "
          f"{sum(1 for i, _ in ucid.values() if i and refs.get(i))} of {len(cases)}")
    if summary:
        Path(summary).write_text(json.dumps({"use_cases": len(cases), "defects": dict(stats)}, ensure_ascii=False),
                                 encoding="utf-8")


if __name__ == "__main__":
    main()

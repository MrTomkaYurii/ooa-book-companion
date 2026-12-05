"""Section 8.1. Checks responsibility assignment (GRASP) in design interactions of system operations.

  python -I chapters/ch08/code/p81/grasp_check.py duties                 — responsibilities derived from the contracts
  python -I chapters/ch08/code/p81/grasp_check.py check <design.grasp> [--json out] [--puml dir]
  python -I chapters/ch08/code/p81/grasp_check.py compare <a.grasp> <b.grasp>

Input: the domain model (domain_v6.puml), roles and contracts (contracts_v6.ct) and a textual description of the
design interactions (.grasp):
  class <Name> «control»|«fabrication»|«adapter»|«repository» [: comment]
  operation <systemOperation>
    <Sender> -> <Receiver> : <message>(arguments) [responsibility; responsibility; ...]
Responsibilities in brackets: “create X”, “set X.attribute” (X.* — all), “link X.role”, “unlink X.role”,
“know X.definition”. “create X” is performed by the sender of the “create” message, the others by the receiver.
Rules:
  K1 Controller    — a system event is received by a «control» class; the controller does not change the state of
                     domain objects itself.
  R1 Completeness  — every responsibility of the contract effect is assigned to somebody.
  C1 Creator       — X is created by a class that contains X (composition), records X (association) or has the
                     initializing data.
  E1 Expert        — an attribute is set, a definition computed, a link formed by the owner itself (or the creator
                     for a new object).
  V1 Visibility    — the sender sees the receiver: association, parameter of the operation, created object,
                     fabrication class.
Metrics: classes, messages, dependency pairs (design CBO), share of controller responsibilities, per class.
"""
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from model_evolution import parse_domain  # noqa: E402
from ssd_check import Model, parse_contracts  # noqa: E402

DOMAIN = ROOT / "chapters/ch07/code/p72/domain_v6.puml"
CT = ROOT / "chapters/ch07/code/p73/contracts_v6.ct"
W = r"[^\W\d][\wʼ]*"
DOM = parse_domain(str(DOMAIN))
ROLES, CONTRACTS, _ = parse_contracts(str(CT))
MODEL = Model(DOM, ROLES)
DEFS = {("Order", "totalValue")}          # OCL definition of delivery_v7.ocl


# ----------------------------------------------------------------------------- responsibilities from contracts
def nav_class(expr, env):
    """The class of the object at the path “variable.role.role”."""
    parts = expr.split(".")
    cls = env.get(parts[0])
    for p in parts[1:]:
        if cls is None or (cls, p) not in MODEL.roles:
            return None
        cls = MODEL.roles[(cls, p)][3]
    return cls


def duties(c):
    env = {n: t for n, t in c.params}
    out = []

    def knowledge(text):
        for m in re.finditer(r"(" + W + r"(?:\." + W + r")*)\.(" + W + r")", text):
            cls = nav_class(m.group(1), env)
            if cls and (cls, m.group(2)) in DEFS:
                out.append(("know", cls, m.group(2)))

    def walk(nodes):
        for _, t, ch in nodes:
            m = re.match(r"create (" + W + r") : (" + W + r")", t)
            if m:
                env[m.group(1)] = m.group(2)
                out.append(("create", m.group(2), None))
            m = re.match(r"set (.+)\.(" + W + r") :=(.*)", t)
            if m:
                out.append(("set", nav_class(m.group(1), env), m.group(2)))
                knowledge(m.group(3))
            m = re.match(r"(link|unlink) (" + W + r"(?:\." + W + r")*)\.(" + W + r")\s*(?::=|\+=|$)", t)
            if m:
                out.append((m.group(1), nav_class(m.group(2), env), m.group(3)))
            m = re.match(r"let (" + W + r") := (.+)", t)
            if m:
                env[m.group(1)] = nav_class(m.group(2), env)
            m = re.match(r"for (" + W + r") in", t)
            if m:
                env[m.group(1)] = "CartItem"
            walk(ch)
    walk(c.effect)
    seen, uniq = set(), []
    for d in out:
        if d not in seen:
            seen.add(d)
            uniq.append(d)
    return uniq


def fmt(d):
    k, c, f = d
    return f"{k} {c}" + (f".{f}" if f else "")


# ----------------------------------------------------------------------------------- parsing .grasp
class Design:
    def __init__(self, path, lenient=False):
        self.path = Path(path)
        self.bad = []            # unrecognised lines (lenient mode — for designs produced by an LLM, section 8.3)
        self.kinds = {}          # class → stereotype
        self.ops = collections.OrderedDict()
        cur = None
        for i, raw in enumerate(self.path.read_text(encoding="utf-8").splitlines(), 1):
            s = re.sub(r"#.*", "", raw).rstrip()
            if not s.strip():
                continue
            m = re.match(r"class (" + W + r")\s*«(\w+)»", s.strip())
            if m:
                self.kinds[m.group(1)] = m.group(2)
                continue
            m = re.match(r"operation (" + W + r")", s.strip())
            if m:
                cur = self.ops[m.group(1)] = []
                continue
            m = re.match(r"\s+(" + W + r")\s*->\s*(" + W + r")\s*:\s*([^\[]+?)\s*(?:\[(.*)\])?\s*$", s)
            if m and cur is not None:
                ds = []
                for part in (m.group(4) or "").split(";"):
                    part = part.strip()
                    if not part:
                        continue
                    k, _, rest = part.partition(" ")
                    for target in rest.split(","):
                        target = target.strip()
                        cls, _, f = target.partition(".")
                        ds.append((k, cls, f or None))
                cur.append({"from": m.group(1), "to": m.group(2), "msg": m.group(3).strip(), "duties": ds, "line": i})
                continue
            if lenient:
                self.bad.append((i, s.strip()))
                continue
            raise SystemExit(f"{self.path.name}:{i}: unrecognised line \"{s.strip()}\"")


def assoc(a, b):
    """Kind of the relation between model classes: “composition” (a contains b), “association” or None."""
    for x in DOM["assocs"]:
        if {x["a"], x["b"]} == {a, b}:
            if x["kind"] == "*--" and x["a"] == a:
                return "composition"
            return "association"
    return None


def matches(need, got):
    k, c, f = need
    return any(g[0] == k and g[1] == c and (g[2] == f or g[2] == "*" or (f is None and g[2] is None)) for g in got)


def check(design):
    contracts = {c.name: c for c in CONTRACTS}
    findings = []
    stats = collections.Counter()
    owner = collections.defaultdict(list)          # class → assigned responsibilities
    pairs = set()
    msgs = 0
    ctrl_ops = collections.defaultdict(set)
    for op, steps in design.ops.items():
        c = contracts.get(op)
        if c is None:
            findings.append(("R1", op, 0, f"operation \"{op}\" is not in the contracts"))
            continue
        params = {t for _, t in c.params}
        created = set()
        got = []
        execs = []
        if not steps or steps[0]["from"] != "System":
            findings.append(("K1", op, steps[0]["line"] if steps else 0, "the first message must come from \"System\""))
        elif design.kinds.get(steps[0]["to"]) != "control":
            findings.append(("K1", op, steps[0]["line"], f"the system event is received by {steps[0]['to']}, not by a «control» class"))
        for s in steps:
            msgs += 1
            a, b = s["from"], s["to"]
            if a != "System":
                pairs.add((a, b))
            # V1 visibility
            if a != "System" and a != b:
                vis = ("association" if assoc(a, b) else "parameter" if (design.kinds.get(a) == "control" and b in params)
                       else "created" if b in created else "fabrication" if design.kinds.get(b) in ("fabrication", "adapter", "repository", "control")
                       else "creation" if "«create»" in s["msg"] else None)
                if vis is None:
                    findings.append(("V1", op, s["line"], f"{a} has no visibility of {b} (no association, parameter or creation)"))
                stats["visibility:" + (vis or "none")] += 1
            for d in s["duties"]:
                got.append(d)
                k, cls, f = d
                execs.append((d, a if k == "create" else b))
                if k == "create":
                    created.add(cls)
                    rel = assoc(a, cls)
                    if design.kinds.get(a) == "control":
                        findings.append(("C1", op, s["line"], f"controller {a} creates {cls} itself (the Creator is a class that contains or records {cls})"))
                    elif rel is None and design.kinds.get(a) not in ("fabrication", "repository"):
                        findings.append(("C1", op, s["line"], f"{a} creates {cls} but neither contains nor records it"))
                    stats["creator:" + (rel or design.kinds.get(a, "other"))] += 1
                    continue
                if design.kinds.get(b) == "control":
                    findings.append(("K1", op, s["line"], f"controller {b} performs \"{fmt(d)}\" itself"))
                if k in ("set", "know") and b != cls:
                    findings.append(("E1", op, s["line"], f"\"{fmt(d)}\" is performed by {b}, not by the owner of the {cls} data"))
                if k in ("link", "unlink") and b != cls and not (cls in created and assoc(b, cls)):
                    target = MODEL.roles.get((cls, f), (None, None, None, None))[3]
                    if b != target:
                        findings.append(("E1", op, s["line"], f"\"{fmt(d)}\" is performed by {b}, not by {cls}"))
        for need in duties(c):
            ex = [e for d, e in execs if matches(need, [d])]
            if not ex:
                findings.append(("R1", op, 0, f"responsibility \"{fmt(need)}\" is not assigned"))
            else:
                owner[ex[0]].append(need)
        for s in steps:
            if design.kinds.get(s["to"]) == "control":
                ctrl_ops[s["to"]].add(op)
    total = sum(len(v) for v in owner.values())
    ctrl = sum(len(v) for k, v in owner.items() if design.kinds.get(k) == "control")
    classes = {x for p in pairs for x in p} | set(owner)
    fanout = collections.Counter(a for a, _ in pairs)
    metrics = {"classes in interactions": len(classes), "messages": msgs, "dependency pairs": len(pairs),
               "max. outgoing dependencies": max(fanout.values()) if fanout else 0,
               "responsibilities": total, "share of controller responsibilities, %": round(100 * ctrl / total, 1) if total else 0,
               "max. responsibilities per class": max((len(v) for v in owner.values()), default=0),
               "controllers": len(ctrl_ops), "max. system operations per controller": max((len(v) for v in ctrl_ops.values()), default=0)}
    return findings, metrics, owner, stats


# ------------------------------------------------------------------------------------- generation
def puml_sequence(design, op, title):
    steps = design.ops[op]
    parts = []
    for s in steps:
        for x in (s["from"], s["to"]):
            if x not in parts:
                parts.append(x)
    out = [f"@startuml {title}", "skinparam monochrome true", "skinparam shadowing false",
           'skinparam defaultFontName "Arial"', "skinparam defaultFontSize 12", "hide footbox",
           "skinparam sequenceMessageAlign center"]
    for p in parts:
        if p == "System":
            out.append('actor "Actor" as System')
        else:
            st = design.kinds.get(p)
            out.append(f'participant "{p}" as {p}' + (f" <<{st}>>" if st else ""))
    for s in steps:
        note = "".join(f"\\n<size:10>[{fmt(d)}]</size>" for d in s["duties"])
        out.append(f"{s['from']} -> {s['to']} : {s['msg']}{note}")
    out.append("@enduml")
    return "\n".join(out)


def puml_dcd(design, title):
    methods = collections.defaultdict(set)
    deps = set()
    for op, steps in design.ops.items():
        for s in steps:
            if s["from"] != "System":
                deps.add((s["from"], s["to"]))
            name = re.sub(r"\(.*", "", s["msg"]).replace("«create»", "create").strip()
            methods[s["to"]].add(name + "()")
    out = [f"@startuml {title}", "skinparam monochrome true", "skinparam shadowing false",
           'skinparam defaultFontName "Arial"', "skinparam defaultFontSize 12", "skinparam classAttributeIconSize 0",
           "hide circle", "hide empty members", "skinparam nodesep 50", "skinparam ranksep 60"]
    for cls in sorted(methods):
        if cls == "System":
            continue
        st = design.kinds.get(cls)
        out.append(f"class {cls}" + (f" <<{st}>>" if st else "") + " {")
        for m in sorted(methods[cls]):
            if m != "create()":
                out.append(f"  +{m}")
        out.append("}")
    seen = set()
    for a, b in sorted(deps):
        if a == b or (b, a) in seen:
            continue
        seen.add((a, b))
        rel = assoc(a, b) or assoc(b, a)
        out.append(f"{a} {'-->' if rel else '..>'} {b}")
    out.append("@enduml")
    return "\n".join(out)


# ------------------------------------------------------------------------------------------ commands
def cmd_duties():
    n = 0
    for c in CONTRACTS:
        ds = duties(c)
        n += len(ds)
        print(f"{c.name} ({c.actor}): " + ("; ".join(fmt(d) for d in ds) or "precondition checks only"))
    print(f"\nTotal doing and knowing responsibilities: {n} in {len(CONTRACTS)} operations")


def cmd_check(path, js=None, puml=None):
    d = Design(path)
    findings, metrics, owner, stats = check(d)
    print(f"=== {Path(path).name}: operations {len(d.ops)}")
    by = collections.Counter(f[0] for f in findings)
    for rule in ("K1", "R1", "C1", "E1", "V1"):
        print(f"  {rule}: {by.get(rule, 0)}")
    for r, op, line, msg in findings:
        print(f"  [{r}] {op} (line {line}): {msg}")
    print("Metrics: " + "; ".join(f"{k} {v}" for k, v in metrics.items()))
    print("Responsibilities by class: " + ", ".join(f"{k} {len(v)}" for k, v in sorted(owner.items(), key=lambda x: -len(x[1]))))
    print("Creators and visibility: " + ", ".join(f"{k} {v}" for k, v in sorted(stats.items())))
    if js:
        Path(js).write_text(json.dumps({"findings": findings, "metrics": metrics, "by_rule": dict(by),
                                        "owner": {k: len(v) for k, v in owner.items()}}, ensure_ascii=False, indent=1),
                            encoding="utf-8")
    if puml:
        out = Path(puml)
        out.mkdir(exist_ok=True)
        stem = Path(path).stem
        for op in d.ops:
            (out / f"{stem}_{op}.puml").write_text(puml_sequence(d, op, f"{stem}_{op}"), encoding="utf-8")
        (out / f"{stem}_dcd.puml").write_text(puml_dcd(d, f"{stem}_dcd"), encoding="utf-8")
        print(f"PlantUML: {len(d.ops)} sequence diagrams and the design class diagram → {out}")


def cmd_compare(a, b):
    ra, rb = check(Design(a)), check(Design(b))
    print(f"{'metric':40} {Path(a).stem:>14} {Path(b).stem:>14}")
    for rule in ("K1", "R1", "C1", "E1", "V1"):
        ca = sum(1 for f in ra[0] if f[0] == rule)
        cb = sum(1 for f in rb[0] if f[0] == rule)
        print(f"{rule + ' violations':40} {ca:14} {cb:14}")
    for k in ra[1]:
        print(f"{k:40} {ra[1][k]:14} {rb[1][k]:14}")


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "duties":
        cmd_duties()
    elif cmd == "check":
        js = args[args.index("--json") + 1] if "--json" in args else None
        pu = args[args.index("--puml") + 1] if "--puml" in args else None
        cmd_check(args[0], js, pu)
    elif cmd == "compare":
        cmd_compare(args[0], args[1])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()

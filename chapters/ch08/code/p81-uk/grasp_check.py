"""Підрозділ 8.1. Перевірка розподілу обов’язків (GRASP) у проєктних взаємодіях системних операцій.

  python -I chapters/ch08/code/p81/grasp_check.py duties                 — обов’язки, виведені з контрактів 6.2/7.3
  python -I chapters/ch08/code/p81/grasp_check.py check <design.grasp> [--json out] [--puml dir]
  python -I chapters/ch08/code/p81/grasp_check.py compare <a.grasp> <b.grasp>

Вхід: модель предметної області (domain_v6.puml), ролі й контракти (contracts_v6.ct) і текстовий опис
проєктних взаємодій (.grasp):
  клас <Імʼя> «control»|«fabrication»|«adapter»|«repository» [: коментар]
  операція <системнаОперація>
    <Відправник> -> <Отримувач> : <повідомлення>(аргументи) [обовʼязок; обовʼязок; ...]
Обов’язки в дужках: «створити X», «встановити X.атрибут» (X.* — усі), «звʼязати X.роль», «розірвати X.роль»,
«знати X.означення». «створити X» виконує відправник повідомлення «create»; решту — отримувач.
Правила:
  К1 Контролер   — системну подію отримує клас «control»; контролер сам не змінює стану обʼєктів предметної області.
  П1 Повнота     — кожен обов’язок ефекту контракту комусь призначено.
  Т1 Творець     — X створює клас, що містить X (композиція), записує X (асоціація) або має дані ініціалізації.
  Е1 Експерт     — атрибут встановлює, означення обчислює, звʼязок створює сам власник (або творець для нового обʼєкта).
  З1 Видимість   — відправник бачить отримувача: асоціація, параметр операції, створений обʼєкт, клас-фабрикація.
Метрики: класи, повідомлення, пари залежностей (CBO проєкту), частка обов’язків контролерів, обов’язки на клас.
"""
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from model_evolution_uk import parse_domain  # noqa: E402
from ssd_check_uk import Model, parse_contracts  # noqa: E402

DOMAIN = ROOT / "chapters/ch07/code/p72-uk/domain_v6.puml"
CT = ROOT / "chapters/ch07/code/p73-uk/contracts_v6.ct"
W = r"[^\W\d][\wʼ]*"
DOM = parse_domain(str(DOMAIN))
ROLES, CONTRACTS, _ = parse_contracts(str(CT))
MODEL = Model(DOM, ROLES)
DEFS = {("Замовлення", "сумаЗначення")}          # означення OCL з delivery_v7.ocl


# ----------------------------------------------------------------------------- обов'язки з контрактів
def nav_class(expr, env):
    """Клас обʼєкта за шляхом «змінна.роль.роль»."""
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
                out.append(("знати", cls, m.group(2)))

    def walk(nodes):
        for _, t, ch in nodes:
            m = re.match(r"створити (" + W + r") : (" + W + r")", t)
            if m:
                env[m.group(1)] = m.group(2)
                out.append(("створити", m.group(2), None))
            m = re.match(r"встановити (.+)\.(" + W + r") :=(.*)", t)
            if m:
                out.append(("встановити", nav_class(m.group(1), env), m.group(2)))
                knowledge(m.group(3))
            m = re.match(r"(звʼязати|розірвати) (" + W + r"(?:\." + W + r")*)\.(" + W + r")\s*(?::=|\+=|$)", t)
            if m:
                out.append((m.group(1), nav_class(m.group(2), env), m.group(3)))
            m = re.match(r"нехай (" + W + r") := (.+)", t)
            if m:
                env[m.group(1)] = nav_class(m.group(2), env)
            m = re.match(r"для (" + W + r") in", t)
            if m:
                env[m.group(1)] = "ПозиціяКошика"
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


# ----------------------------------------------------------------------------------- розбір .grasp
class Design:
    def __init__(self, path, lenient=False):
        self.path = Path(path)
        self.bad = []            # нерозпізнані рядки (режим lenient — для проєктів від LLM, підрозділ 8.3)
        self.kinds = {}          # клас → стереотип
        self.ops = collections.OrderedDict()
        cur = None
        for i, raw in enumerate(self.path.read_text(encoding="utf-8").splitlines(), 1):
            s = re.sub(r"#.*", "", raw).rstrip()
            if not s.strip():
                continue
            m = re.match(r"клас (" + W + r")\s*«(\w+)»", s.strip())
            if m:
                self.kinds[m.group(1)] = m.group(2)
                continue
            m = re.match(r"операція (" + W + r")", s.strip())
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
            raise SystemExit(f"{self.path.name}:{i}: нерозпізнаний рядок «{s.strip()}»")


def assoc(a, b):
    """Вид звʼязку між класами моделі: «композиція» (a містить b), «асоціація» або None."""
    for x in DOM["assocs"]:
        if {x["a"], x["b"]} == {a, b}:
            if x["kind"] == "*--" and x["a"] == a:
                return "композиція"
            return "асоціація"
    return None


def matches(need, got):
    k, c, f = need
    return any(g[0] == k and g[1] == c and (g[2] == f or g[2] == "*" or (f is None and g[2] is None)) for g in got)


def check(design):
    contracts = {c.name: c for c in CONTRACTS}
    findings = []
    stats = collections.Counter()
    owner = collections.defaultdict(list)          # клас → призначені обов’язки
    pairs = set()
    msgs = 0
    ctrl_ops = collections.defaultdict(set)
    for op, steps in design.ops.items():
        c = contracts.get(op)
        if c is None:
            findings.append(("П1", op, 0, f"операції «{op}» немає в контрактах"))
            continue
        params = {t for _, t in c.params}
        created = set()
        got = []
        execs = []
        if not steps or steps[0]["from"] != "Система":
            findings.append(("К1", op, steps[0]["line"] if steps else 0, "перше повідомлення має надходити від «Система»"))
        elif design.kinds.get(steps[0]["to"]) != "control":
            findings.append(("К1", op, steps[0]["line"], f"системну подію отримує {steps[0]['to']}, а не клас «control»"))
        for s in steps:
            msgs += 1
            a, b = s["from"], s["to"]
            if a != "Система":
                pairs.add((a, b))
            # З1 видимість
            if a != "Система" and a != b:
                vis = ("асоціація" if assoc(a, b) else "параметр" if (design.kinds.get(a) == "control" and b in params)
                       else "створений" if b in created else "фабрикація" if design.kinds.get(b) in ("fabrication", "adapter", "repository", "control")
                       else "створення" if "«create»" in s["msg"] else None)
                if vis is None:
                    findings.append(("З1", op, s["line"], f"{a} не має видимості {b} (немає асоціації, параметра чи створення)"))
                stats["видимість:" + (vis or "немає")] += 1
            for d in s["duties"]:
                got.append(d)
                k, cls, f = d
                execs.append((d, a if k == "створити" else b))
                if k == "створити":
                    created.add(cls)
                    rel = assoc(a, cls)
                    if design.kinds.get(a) == "control":
                        findings.append(("Т1", op, s["line"], f"контролер {a} сам створює {cls} (Творець — клас, що містить або записує {cls})"))
                    elif rel is None and design.kinds.get(a) not in ("fabrication", "repository"):
                        findings.append(("Т1", op, s["line"], f"{a} створює {cls}, але не містить і не записує його"))
                    stats["творець:" + (rel or design.kinds.get(a, "інше"))] += 1
                    continue
                if design.kinds.get(b) == "control":
                    findings.append(("К1", op, s["line"], f"контролер {b} сам виконує «{fmt(d)}»"))
                if k in ("встановити", "знати") and b != cls:
                    findings.append(("Е1", op, s["line"], f"«{fmt(d)}» виконує {b}, а не власник даних {cls}"))
                if k in ("звʼязати", "розірвати") and b != cls and not (cls in created and assoc(b, cls)):
                    target = MODEL.roles.get((cls, f), (None, None, None, None))[3]
                    if b != target:
                        findings.append(("Е1", op, s["line"], f"«{fmt(d)}» виконує {b}, а не {cls}"))
        for need in duties(c):
            ex = [e for d, e in execs if matches(need, [d])]
            if not ex:
                findings.append(("П1", op, 0, f"обов’язок «{fmt(need)}» не призначено"))
            else:
                owner[ex[0]].append(need)
        for s in steps:
            if design.kinds.get(s["to"]) == "control":
                ctrl_ops[s["to"]].add(op)
    total = sum(len(v) for v in owner.values())
    ctrl = sum(len(v) for k, v in owner.items() if design.kinds.get(k) == "control")
    classes = {x for p in pairs for x in p} | set(owner)
    fanout = collections.Counter(a for a, _ in pairs)
    metrics = {"класів у взаємодіях": len(classes), "повідомлень": msgs, "пар залежностей": len(pairs),
               "макс. вихідних залежностей": max(fanout.values()) if fanout else 0,
               "обов’язків": total, "частка обов’язків контролерів, %": round(100 * ctrl / total, 1) if total else 0,
               "макс. обов’язків на клас": max((len(v) for v in owner.values()), default=0),
               "контролерів": len(ctrl_ops), "макс. системних операцій на контролер": max((len(v) for v in ctrl_ops.values()), default=0)}
    return findings, metrics, owner, stats


# ------------------------------------------------------------------------------------- генерація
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
        if p == "Система":
            out.append('actor "Актор" as Система')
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
            if s["from"] != "Система":
                deps.add((s["from"], s["to"]))
            name = re.sub(r"\(.*", "", s["msg"]).replace("«create»", "create").strip()
            methods[s["to"]].add(name + "()")
    out = [f"@startuml {title}", "skinparam monochrome true", "skinparam shadowing false",
           'skinparam defaultFontName "Arial"', "skinparam defaultFontSize 12", "skinparam classAttributeIconSize 0",
           "hide circle", "hide empty members", "skinparam nodesep 50", "skinparam ranksep 60"]
    for cls in sorted(methods):
        if cls == "Система":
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


# ------------------------------------------------------------------------------------------ команди
def cmd_duties():
    n = 0
    for c in CONTRACTS:
        ds = duties(c)
        n += len(ds)
        print(f"{c.name} ({c.actor}): " + ("; ".join(fmt(d) for d in ds) or "лише перевірки передумов"))
    print(f"\nУсього обов’язків дії й знання: {n} у {len(CONTRACTS)} операціях")


def cmd_check(path, js=None, puml=None):
    d = Design(path)
    findings, metrics, owner, stats = check(d)
    print(f"=== {Path(path).name}: операцій {len(d.ops)}")
    by = collections.Counter(f[0] for f in findings)
    for rule in ("К1", "П1", "Т1", "Е1", "З1"):
        print(f"  {rule}: {by.get(rule, 0)}")
    for r, op, line, msg in findings:
        print(f"  [{r}] {op} (рядок {line}): {msg}")
    print("Метрики: " + "; ".join(f"{k} {v}" for k, v in metrics.items()))
    print("Обов’язки за класами: " + ", ".join(f"{k} {len(v)}" for k, v in sorted(owner.items(), key=lambda x: -len(x[1]))))
    print("Творці й видимість: " + ", ".join(f"{k} {v}" for k, v in sorted(stats.items())))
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
        print(f"PlantUML: {len(d.ops)} діаграм послідовності і діаграма проєктних класів → {out}")


def cmd_compare(a, b):
    ra, rb = check(Design(a)), check(Design(b))
    print(f"{'показник':40} {Path(a).stem:>14} {Path(b).stem:>14}")
    for rule in ("К1", "П1", "Т1", "Е1", "З1"):
        ca = sum(1 for f in ra[0] if f[0] == rule)
        cb = sum(1 for f in rb[0] if f[0] == rule)
        print(f"{'порушень ' + rule:40} {ca:14} {cb:14}")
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

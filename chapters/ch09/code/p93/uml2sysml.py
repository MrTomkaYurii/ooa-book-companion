"""Підрозділ 9.3. Експеримент: модель аналізу кейсу (UML 2.5.1 + OCL 2.4) → SysML v2 textual.

Питання: що з domain_v6.puml і delivery_v7.ocl переноситься в SysML v2 детермінованим правилом,
а що потребує рішення аналітика (табл. 9.18* — номер попередній).

Правила (табл. 9.14*):
  class                → part def           («dataType» → attribute def; enumeration → enum def)
  атрибут a : T [m]    → attribute a : T [m];   /a (похідний) → attribute a : T;  // derived — рішення
  композиція A *-- B   → у A: part роль : B [кратність]
  асоціація A -- B     → у A: ref part роль : B [кратність] (і навпаки) — двонапрямність = рішення
  inv OCL простого виду → constraint def + assert constraint у part def (вираз — як є, позначка «перевірити»)
  init                 → значення за замовчуванням атрибута
  oclIsInState, @pre, часові оператори, def → «не перенесено автоматично»
Автомат (order_states_v6.puml) і контракти (.ct) — у каркасі лише облік, переклад — TODO.

Команди:
  python chapters/ch09/code/p93/uml2sysml.py translate   # out/domain_v6.sysml
  python chapters/ch09/code/p93/uml2sysml.py report      # out/coverage.json + таблиця в консоль
  python chapters/ch09/code/p93/uml2sysml.py llm --dry-run   # лише готує запит до qwen3:14b (Ollama), НЕ надсилає

Синтаксис SysML v2 скрипт не валідує; перевірка — локально в SysML v2 Pilot Implementation (якщо встановлено).
Дані кейсу назовні не відправляються.
"""
import collections
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BOOK = HERE.parents[2]
DOMAIN = BOOK / "ch07/code/p72-uk/domain_v6.puml"
OCL = BOOK / "ch07/code/p73-uk/delivery_v7.ocl"
STATES = BOOK / "ch06/code/p63-uk/order_states_v6.puml"
CONTRACTS = BOOK / "ch07/code/p73-uk/contracts_v6.ct"
OUT = HERE / "out"

PRIM = {"String": "ScalarValues::String", "Integer": "ScalarValues::Integer",
        "Real": "ScalarValues::Real", "Boolean": "ScalarValues::Boolean"}


# ---------- розбір PlantUML ----------
def parse_puml(text):
    """Повертає {'classes': {ім'я: {'kind', 'attrs': [(ім'я, тип, крат, похідний)], 'literals'}}, 'assocs': [...]}."""
    classes, assocs = {}, []
    cur = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("'") or line.startswith("skinparam") or line.startswith("hide"):
            continue
        m = re.match(r"(class|enum)\s+(\S+)\s*(<<(\w+)>>)?\s*\{", line)
        if m:
            kind = "enum" if m.group(1) == "enum" else ("datatype" if m.group(4) == "dataType" else "class")
            cur = classes.setdefault(m.group(2), {"kind": kind, "attrs": [], "literals": []})
            continue
        if line == "}":
            cur = None
            continue
        if cur is not None:
            if cur["kind"] == "enum":
                cur["literals"].append(line)
            else:
                a = re.match(r"(/)?(\S+)\s*:\s*(\S+)(\s*\[([^\]]+)\])?", line)
                if a:
                    cur["attrs"].append((a.group(2), a.group(3), a.group(5) or "1", bool(a.group(1))))
            continue
        r = re.match(r'(\S+)\s+"([^"]+)"\s+(\*--|--)\s+"([^"]+)"\s+(\S+)\s*:\s*(.+?)\s*>?$', line)
        if r:
            assocs.append({"a": r.group(1), "ma": r.group(2), "kind": "comp" if r.group(3) == "*--" else "assoc",
                           "mb": r.group(4), "b": r.group(5), "name": r.group(6).rstrip(" >")})
    return {"classes": classes, "assocs": assocs}


def parse_roles(ct_text):
    """Ролі асоціацій з блоку 'ролі:' контрактів: (A, B) -> (рольA, рольB)."""
    roles = {}
    block = re.search(r"ролі:(.*?)кінець", ct_text, re.S)
    for line in (block.group(1).splitlines() if block else []):
        m = re.match(r"\s*(\S+)\s+--\s+(\S+)\s*:\s*(\S+)\s*/\s*(\S+)", line)
        if m:
            roles[(m.group(1), m.group(2))] = (m.group(3), m.group(4))
    return roles


# ---------- розбір OCL ----------
NOT_AUTO = [("oclIsInState", "стан автомата в OCL — відповідник через state у SysML v2, рішення"),
            ("@pre", "значення до операції — лише в контрактах"),
            ("allInstances", "квантор за екстенсіоналом класу — немає прямого відповідника"),
            ("oclIsUndefined", "необовʼязковість [0..1] — перевірити семантику порожнього значення")]


def parse_ocl(text):
    items, ctx = [], None
    lines = [l for l in text.splitlines() if not l.strip().startswith("--")]
    joined = "\n".join(lines)
    for chunk in re.split(r"\n(?=context\s)", joined):
        m = re.match(r"context\s+(\S+)", chunk.strip())
        if not m:
            continue
        ctx = m.group(1)
        for kind, name, body in re.findall(r"(inv|def|init)\s*(\w*)\s*:\s*(.+?)(?=\n\s*(?:inv|def|init)\b|\Z)", chunk, re.S):
            body = " ".join(body.split())
            status, why = "auto", ""
            if kind == "def":
                status, why = "manual", "означення def — переносити як calc def / вираз атрибута"
            elif kind == "init":
                status, why = "auto", "значення за замовчуванням"
            for pat, reason in NOT_AUTO:
                if pat in body:
                    status, why = "manual", reason
            items.append({"context": ctx, "kind": kind, "name": name or "(без імені)", "body": body,
                          "status": status, "why": why})
    return items


# ---------- генерація SysML v2 ----------
def mult(m):
    return "" if m == "1" else f"[{m.replace('..', '..').replace('*', '*')}]"


ITER = ("forAll", "exists", "select", "reject", "collect", "any", "isUnique", "one")


def ocl_to_sysml(body):
    """Синтаксичне перенесення виразу OCL у вираз KerML/SysML v2.

    Правила: self. прибирається (контекст — власник ознаки); = → ==, <> → !=;
    кол->ітер(x | e) → кол->ітер {in x; e}; кол->size()/isEmpty()/notEmpty()/sum() лишаються викликами через ->;
    Тип::літерал лишається. Результат не валідовано інструментом SysML v2 і позначається «перевірити».
    """
    e = re.sub(r"\s*endpackage\s*$", "", body).replace("self.", "")
    e = re.sub(r"<>", " != ", e)
    e = re.sub(r"(?<![<>=!:])=(?!=)", " == ", e)
    e = re.sub(r"\s+", " ", e)
    for _ in range(4):  # вкладені ітератори
        e = re.sub(r"->(%s)\((\w+)\s*\|\s*([^()]*(?:\([^()]*\)[^()]*)*)\)" % "|".join(ITER),
                   lambda m: "->%s {in %s; %s}" % (m.group(1), m.group(2), m.group(3).strip()), e)
    return e.strip()


# ---------- автомат станів ----------
def parse_states(text):
    """Переходи 'A --> B : подія [сторож] / ефект', дії станів і вкладеність (складені стани, регіони '--')."""
    trans, acts, regions = [], {}, 0
    parent, stack, region_of = {}, [], {}
    for raw in text.splitlines():
        line = raw.strip()
        cont = stack[-1] if stack else None
        reg = region_of.get(cont, 0) if cont else 0
        if line == "--":
            regions += 1
            region_of[cont] = reg + 1
            continue
        m = re.match(r"state\s+(\S+)\s*\{$", line)
        if m:
            parent[m.group(1)] = (cont, reg)
            stack.append(m.group(1))
            continue
        if line == "}" and stack:
            stack.pop()
            continue
        m = re.match(r"(\S+)\s*-->\s*(\S+)\s*(?::\s*(.*))?$", line)
        if m:
            lab = m.group(3) or ""
            ev = re.match(r"\s*([^\[/]*)", lab).group(1).strip()
            g = re.search(r"\[(.*?)\]", lab)
            ef = re.search(r"/\s*(.*)$", lab)
            for x in (m.group(1), m.group(2)):
                if x != "[*]" and (x not in parent or (cont and parent[x][0] is None)):
                    parent[x] = (cont, reg)
            trans.append({"src": m.group(1), "dst": m.group(2), "event": ev, "in": (cont, reg),
                          "guard": g.group(1) if g else "", "effect": ef.group(1).strip() if ef else ""})
            continue
        a = re.match(r"state\s+(\S+)\s*:\s*(entry|exit|defer)\s*/\s*(.+)$", line)
        if a:
            acts.setdefault(a.group(1), []).append((a.group(2), a.group(3)))
            if a.group(1) not in parent or (cont and parent[a.group(1)][0] is None):
                parent[a.group(1)] = (cont, reg)
    return trans, acts, regions, parent, region_of


def classify_transition(t):
    """auto — переноситься правилом; auto* — правилом, але потрібна перевірка; manual — рішення аналітика."""
    if "oclIsInState" in t["guard"]:
        return "manual", "сторож за конфігурацією ортогональних регіонів — у SysML v2 через стан частини/подію, рішення"
    if t["event"].startswith("after("):
        return "auto*", "часова подія after → accept after з одиницями ISQ; перевірити одиниці"
    if t["src"] == "[*]" or t["dst"] == "[*]":
        return "auto", "початковий/кінцевий псевдостан → entry; then / done"
    if t["guard"]:
        return "auto*", "сторож OCL → if <вираз>; вираз перенесено синтаксично"
    return "auto", ""


REGION_NAMES = {("Виконання", 0): "Кухня", ("Виконання", 1): "Курʼєр"}


def _qual(st, container, parent):
    """Ім'я стану відносно контейнера: вкладені стани кваліфікуються (Зовнішній::внутрішній)."""
    path, x = [st], st
    while parent.get(x, (None, 0))[0] not in (None, container):
        x = parent[x][0]
        path.insert(0, x)
    if parent.get(x, (None, 0))[0] != container and container is not None:
        return st
    return "::".join(path)


def _top(st, container, parent):
    x = st
    while parent.get(x, (None, 0))[0] not in (container,) and parent.get(x, (None, 0))[0] is not None:
        x = parent[x][0]
    return x


def _transition_line(i, t, container=None, parent=None):
    ev = t["event"]
    if ev.startswith("after("):
        v = re.match(r"after\((\d+)\s*(\S+)\)", ev)
        acc = f"accept after {v.group(1)} [{'min' if v.group(2).startswith('хв') else v.group(2)}]" if v else "accept after ..."
    else:
        acc = f"accept {ev[0].upper() + ev[1:]}" if ev else ""
    guard = ""
    if t["guard"] and "oclIsInState" not in t["guard"]:
        guard = " if " + ocl_to_sysml(re.sub(r"(?<!::)\bготівка\b", "СпосібОплати::готівка", t["guard"]))
    elif t["guard"]:
        guard = " /* сторож за станами регіонів — рішення аналітика */"
    eff = f" do action {t['effect'].split(';')[0].strip()}" if t["effect"] else ""
    src, dst = (_qual(t["src"], container, parent), _qual(t["dst"], container, parent)) if parent else (t["src"], t["dst"])
    return f"transition t{i} first {src} {acc}{guard}{eff} then {dst};"


def states_to_sysml(trans, acts, parent, region_of):
    children = collections.defaultdict(list)
    for st, (c, r) in parent.items():
        children[(c, r)].append(st)
    tr_in = collections.defaultdict(list)
    for i, t in enumerate(trans, 1):
        tr_in[t["in"]].append((i, t))

    def emit(container, reg, ind):
        out = []
        for i, t in tr_in[(container, reg)]:
            if t["src"] == "[*]":
                out.append(ind + f"entry; then {_top(t['dst'], container, parent)};")
        for st in children[(container, reg)]:
            body = []
            for kind, act in acts.get(st, []):
                if kind == "defer":
                    body.append(ind + "    " + f"// НЕ ПЕРЕНЕСЕНО: defer / {act} — у SysML v2 немає відкладених подій")
                else:
                    body.append(ind + "    " + f"{kind} action {act.split('(')[0].strip()};")
            nreg = region_of.get(st, 0) + 1 if st in region_of else 1
            if (st, 0) in children or st in region_of:
                if st in region_of:
                    out.append(ind + f"state {st} parallel {{")
                    out += body
                    for r in range(nreg):
                        out.append(ind + f"    state {REGION_NAMES.get((st, r), f'регіон{r + 1}')} {{")
                        out += emit(st, r, ind + "        ")
                        out.append(ind + "    }")
                else:
                    out.append(ind + f"state {st} {{")
                    out += body
                    out += emit(st, 0, ind + "    ")
                out.append(ind + "}")
            elif body:
                out.append(ind + f"state {st} {{")
                out += body
                out.append(ind + "}")
            else:
                out.append(ind + f"state {st};")
        for i, t in tr_in[(container, reg)]:
            if t["src"] == "[*]":
                continue
            if t["dst"] == "[*]":
                out.append(ind + f"transition t{i} first {t['src']} then done;")
            else:
                out.append(ind + _transition_line(i, t, container, parent))
        return out

    return ["    state def ЖиттєвийЦиклЗамовлення {"] + emit(None, 0, "        ") + ["    }"]


# ---------- контракти ----------
def parse_contracts(ct_text):
    ops = []
    for m in re.finditer(r"^операція\s+(\w+)\((.*?)\)(?:\s*:\s*(\S+))?\n(.*?)^кінець", ct_text, re.S | re.M):
        body = m.group(4)
        pre = re.findall(r"^\s*pre\s+(\w+):\s*(.+)$", body, re.M)
        post = re.findall(r"^\s*post\s+(\w+):\s*(.+)$", body, re.M)
        ops.append({"name": m.group(1), "params": m.group(2), "result": m.group(3) or "",
                    "pre": pre, "post": post, "effect": "ефект:" in body})
    return ops


def contract_to_sysml(op):
    out = [f"    action def {op['name'][0].upper() + op['name'][1:]} {{"]
    for prm in re.split(r",\s*(?![^()]*\))", op["params"]):
        if ":" in prm:
            n, t = [x.strip() for x in prm.split(":", 1)]
            t = "Позиція[1..*]" if t.startswith("Sequence(Tuple") else t
            out.append(f"        in {n} : {t};")
    if op["result"]:
        out.append(f"        out result : {op['result']};")
    for n, e in op["pre"]:
        out.append(f"        assert constraint {n} {{ {ocl_to_sysml(e)} }}  // pre; перевірити")
    for n, e in op["post"]:
        if "@pre" in e or "oclIsNew" in e:
            out.append(f"        // НЕ ПЕРЕНЕСЕНО post {n}: @pre/oclIsNew — немає прямого відповідника, рішення")
        else:
            out.append(f"        // post {n}: {{ {ocl_to_sysml(e)} }} — місце (після дії) обирає аналітик")
    out.append("    }")
    return out


def to_sysml(model, roles, ocl):
    C, out = model["classes"], ["package Доставка {", "    private import ScalarValues::*;", ""]
    for name, c in C.items():
        if c["kind"] == "enum":
            out.append(f"    enum def {name} {{ " + " ".join(f"enum {l};" for l in c["literals"]) + " }")
    out.append("")
    for name, c in C.items():
        if c["kind"] == "datatype":
            out.append(f"    attribute def {name} {{")
            out += [f"        attribute {a} : {PRIM.get(t, t).split('::')[-1]}{mult(m)};" for a, t, m, _ in c["attrs"]]
            out.append("    }")
    out.append("")
    for name, c in C.items():
        if c["kind"] != "class":
            continue
        out.append(f"    part def {name} {{")
        for a, t, m, der in c["attrs"]:
            init = next((o for o in ocl if o["kind"] == "init" and o["context"] == f"{name}::{a}"), None)
            dflt = f" default {init['body'].split('::')[-1]}" if init else ""
            note = "  // похідний (/): вираз — рішення аналітика" if der else ""
            out.append(f"        attribute {a} : {PRIM.get(t, t).split('::')[-1]}{mult(m)}{dflt};{note}")
        for s in model["assocs"]:
            for me, other, m_other, side in ((s["a"], s["b"], s["mb"], 1), (s["b"], s["a"], s["ma"], 0)):
                if me != name:
                    continue
                r = roles.get((s["a"], s["b"]))
                role = r[side] if r else other[0].lower() + other[1:]
                if s["kind"] == "comp" and side == 1:
                    out.append(f"        part {role} : {other}{mult(m_other)};  // композиція «{s['name']}»")
                else:
                    out.append(f"        ref part {role} : {other}{mult(m_other)};  // «{s['name']}»")
        for o in ocl:
            if o["kind"] == "inv" and o["context"] == name:
                if o["status"] == "auto":
                    out.append(f"        assert constraint {o['name']} {{ {ocl_to_sysml(o['body'])} }}  // перевірити")
                else:
                    out.append(f"        // НЕ ПЕРЕНЕСЕНО {o['name']}: {o['why']}")
        out.append("    }")
    trans, acts, _, parent, region_of = parse_states(STATES.read_text(encoding="utf-8"))
    out.append("")
    out += states_to_sysml(trans, acts, parent, region_of)
    for op in parse_contracts(CONTRACTS.read_text(encoding="utf-8") if CONTRACTS.exists() else ""):
        out.append("")
        out += contract_to_sysml(op)
    out.append("}")
    return "\n".join(out) + "\n"


# ---------- облік покриття ----------
def coverage(model, ocl, states_text, ct_text):
    C = model["classes"]
    rows = [
        ("класи → part def", sum(c["kind"] == "class" for c in C.values()), "auto"),
        ("типи даних → attribute def", sum(c["kind"] == "datatype" for c in C.values()), "auto"),
        ("переліки → enum def", sum(c["kind"] == "enum" for c in C.values()), "auto"),
        ("атрибути", sum(not d for c in C.values() for *_, d in c["attrs"]), "auto"),
        ("похідні атрибути", sum(d for c in C.values() for *_, d in c["attrs"]), "manual"),
        ("композиції → part", sum(a["kind"] == "comp" for a in model["assocs"]), "auto"),
        ("асоціації → ref part ×2", sum(a["kind"] == "assoc" for a in model["assocs"]), "auto*"),
        ("OCL init → default", sum(o["kind"] == "init" for o in ocl), "auto"),
        ("OCL inv (синтаксично)", sum(o["kind"] == "inv" and o["status"] == "auto" for o in ocl), "auto*"),
        ("OCL inv/def (рішення)", sum(o["status"] == "manual" for o in ocl), "manual"),
    ]
    trans, acts, regions, _, _ = parse_states(states_text)
    cls = collections.Counter(classify_transition(t)[0] for t in trans)
    for st in ("auto", "auto*", "manual"):
        rows.append((f"переходи автомата v6 ({st})", cls.get(st, 0), st))
    nact = sum(1 for L in acts.values() for k, _ in L if k != "defer")
    ndef = sum(1 for L in acts.values() for k, _ in L if k == "defer")
    rows.append(("дії entry/exit станів", nact, "auto"))
    rows.append(("відкладені події (defer)", ndef, "lost"))
    rows.append(("ортогональні регіони → parallel", 1 if regions else 0, "auto*"))
    ops = parse_contracts(ct_text)
    rows.append(("операції контрактів → action def", len(ops), "auto"))
    rows.append(("передумови pre → assert constraint", sum(len(o["pre"]) for o in ops), "auto*"))
    npost = sum(len(o["post"]) for o in ops)
    nlost = sum(1 for o in ops for _, e in o["post"] if "@pre" in e or "oclIsNew" in e)
    rows.append(("постумови post (без @pre)", npost - nlost, "manual"))
    rows.append(("постумови з @pre / oclIsNew", nlost, "lost"))
    rows.append(("ефекти операцій (мова ефектів)", sum(o["effect"] for o in ops), "manual"))
    return [{"конструкція": r[0], "кількість": r[1], "статус": r[2]} for r in rows]


def load():
    model = parse_puml(DOMAIN.read_text(encoding="utf-8"))
    ct = CONTRACTS.read_text(encoding="utf-8") if CONTRACTS.exists() else ""
    ocl = parse_ocl(OCL.read_text(encoding="utf-8"))
    st = STATES.read_text(encoding="utf-8") if STATES.exists() else ""
    return model, parse_roles(ct), ocl, st, ct


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "report"
    OUT.mkdir(exist_ok=True)
    model, roles, ocl, st, ct = load()
    if cmd == "translate":
        (OUT / "domain_v6.sysml").write_text(to_sysml(model, roles, ocl), encoding="utf-8")
        print("записано", OUT / "domain_v6.sysml")
    elif cmd == "report":
        rows = coverage(model, ocl, st, ct)
        (OUT / "coverage.json").write_text(json.dumps({"rows": rows, "ocl": ocl}, ensure_ascii=False, indent=1),
                                           encoding="utf-8")
        for r in rows:
            print(f"{r['конструкція']:<30} {r['кількість']:>4}  {r['статус']}")
        tot = collections.Counter()
        for r in rows:
            tot[r["статус"]] += r["кількість"]
        print("разом:", dict(tot), "усього", sum(tot.values()))
        print("auto — правилом без рішень; auto* — правилом, семантику перевіряє аналітик; manual — рішення; lost — немає відповідника")
    elif cmd == "llm":
        # Каркас: запит готується, але не надсилається (див. p91/pipeline_demo.py: ask()).
        prompt = ("Переклади модель предметної області (PlantUML, UML 2.5.1) і обмеження OCL у SysML v2 textual "
                  "notation. Поверни один блок коду package.\n\n" + DOMAIN.read_text(encoding="utf-8")
                  + "\n\n" + OCL.read_text(encoding="utf-8"))
        (OUT / "llm_prompt.txt").write_text(prompt, encoding="utf-8")
        print("запит записано в out/llm_prompt.txt;", "прогін LLM у каркасі не виконується"
              if "--dry-run" in sys.argv else "TODO: виклик Ollama localhost:11434 (qwen3:14b), t=0 зерно 1; t=0.7 зерна 2,3")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()

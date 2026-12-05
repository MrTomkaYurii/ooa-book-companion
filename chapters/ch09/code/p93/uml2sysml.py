"""Section 9.3. Experiment: the case analysis model (UML 2.5.1 + OCL 2.4) → SysML v2 textual notation.

Question: what of domain_v6.puml and delivery_v7.ocl is carried over to SysML v2 by a deterministic rule,
and what needs a decision of the analyst (the coverage table of 9.3).

Rules:
  class                → part def           («dataType» → attribute def; enumeration → enum def)
  attribute a : T [m]  → attribute a : T [m];   /a (derived) → attribute a : T;  // derived — decision
  composition A *-- B  → in A: part role : B [multiplicity]
  association A -- B   → in A: ref part role : B [multiplicity] (and back) — bidirectionality is a decision
  simple OCL inv       → constraint def + assert constraint in the part def (expression as is, marked "check")
  init                 → default value of the attribute
  oclIsInState, @pre, temporal operators, def → "not carried over automatically"
The state machine (order_states_v6.puml) and the contracts (.ct) are translated only as a skeleton.

Commands:
  python chapters/ch09/code/p93/uml2sysml.py translate   # out/domain_v6.sysml
  python chapters/ch09/code/p93/uml2sysml.py report      # out/coverage.json + a table on the console
  python chapters/ch09/code/p93/uml2sysml.py llm --dry-run   # only prepares the prompt for qwen3:14b (Ollama), does NOT send it

The script does not validate SysML v2 syntax; check it locally with the SysML v2 Pilot Implementation (if installed).
No case data is sent outside.
"""
import collections
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BOOK = HERE.parents[2]
DOMAIN = BOOK / "ch07/code/p72/domain_v6.puml"
OCL = BOOK / "ch07/code/p73/delivery_v7.ocl"
STATES = BOOK / "ch06/code/p63/order_states_v6.puml"
CONTRACTS = BOOK / "ch07/code/p73/contracts_v6.ct"
OUT = HERE / "out"

PRIM = {"String": "ScalarValues::String", "Integer": "ScalarValues::Integer",
        "Real": "ScalarValues::Real", "Boolean": "ScalarValues::Boolean"}


# ---------- PlantUML parsing ----------
def parse_puml(text):
    """Returns {'classes': {name: {'kind', 'attrs': [(name, type, mult, derived)], 'literals'}}, 'assocs': [...]}."""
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
    """Association roles from the 'roles:' block of the contracts: (A, B) -> (roleA, roleB)."""
    roles = {}
    block = re.search(r"roles:(.*?)\nend", ct_text, re.S)
    for line in (block.group(1).splitlines() if block else []):
        m = re.match(r"\s*(\S+)\s+--\s+(\S+)\s*:\s*(\S+)\s*/\s*(\S+)", line)
        if m:
            roles[(m.group(1), m.group(2))] = (m.group(3), m.group(4))
    return roles


# ---------- OCL parsing ----------
NOT_AUTO = [("oclIsInState", "state machine state in OCL — counterpart via state in SysML v2, a decision"),
            ("@pre", "value before the operation — only in contracts"),
            ("allInstances", "quantifier over the class extent — no direct counterpart"),
            ("oclIsUndefined", "optionality [0..1] — check the semantics of the empty value")]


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
                status, why = "manual", "def definition — carry over as calc def / attribute expression"
            elif kind == "init":
                status, why = "auto", "default value"
            for pat, reason in NOT_AUTO:
                if pat in body:
                    status, why = "manual", reason
            items.append({"context": ctx, "kind": kind, "name": name or "(unnamed)", "body": body,
                          "status": status, "why": why})
    return items


# ---------- SysML v2 generation ----------
def mult(m):
    return "" if m == "1" else f"[{m.replace('..', '..').replace('*', '*')}]"


ITER = ("forAll", "exists", "select", "reject", "collect", "any", "isUnique", "one")


def ocl_to_sysml(body):
    """Syntactic transfer of an OCL expression into a KerML/SysML v2 expression.

    Rules: self. is removed (the context is the owner of the feature); = → ==, <> → !=;
    col->iter(x | e) → col->iter {in x; e}; col->size()/isEmpty()/notEmpty()/sum() stay calls through ->;
    Type::literal stays. The result is not validated by a SysML v2 tool and is marked "check".
    """
    e = re.sub(r"\s*endpackage\s*$", "", body).replace("self.", "")
    e = re.sub(r"<>", " != ", e)
    e = re.sub(r"(?<![<>=!:])=(?!=)", " == ", e)
    e = re.sub(r"\s+", " ", e)
    for _ in range(4):  # nested iterators
        e = re.sub(r"->(%s)\((\w+)\s*\|\s*([^()]*(?:\([^()]*\)[^()]*)*)\)" % "|".join(ITER),
                   lambda m: "->%s {in %s; %s}" % (m.group(1), m.group(2), m.group(3).strip()), e)
    return e.strip()


# ---------- state machine ----------
def parse_states(text):
    """Transitions 'A --> B : event [guard] / effect', state actions and nesting (composite states, regions '--')."""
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
    """auto — carried over by a rule; auto* — by a rule but needs a check; manual — a decision of the analyst."""
    if "oclIsInState" in t["guard"]:
        return "manual", "guard on the configuration of orthogonal regions — in SysML v2 via a part state/event, a decision"
    if t["event"].startswith("after("):
        return "auto*", "time event after → accept after with ISQ units; check the units"
    if t["src"] == "[*]" or t["dst"] == "[*]":
        return "auto", "initial/final pseudostate → entry; then / done"
    if t["guard"]:
        return "auto*", "OCL guard → if <expression>; the expression is carried over syntactically"
    return "auto", ""


REGION_NAMES = {("Execution", 0): "Kitchen", ("Execution", 1): "Courier"}


def _qual(st, container, parent):
    """State name relative to the container: nested states are qualified (Outer::inner)."""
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
        acc = f"accept after {v.group(1)} [{v.group(2)}]" if v else "accept after ..."
    else:
        acc = f"accept {ev[0].upper() + ev[1:]}" if ev else ""
    guard = ""
    if t["guard"] and "oclIsInState" not in t["guard"]:
        guard = " if " + ocl_to_sysml(re.sub(r"(?<!::)\bcash\b", "PaymentMethod::cash", t["guard"]))
    elif t["guard"]:
        guard = " /* guard on region states — the analyst's decision */"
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
                    body.append(ind + "    " + f"// NOT CARRIED OVER: defer / {act} — there are no deferred events")
                else:
                    body.append(ind + "    " + f"{kind} action {act.split('(')[0].strip()};")
            nreg = region_of.get(st, 0) + 1 if st in region_of else 1
            if (st, 0) in children or st in region_of:
                if st in region_of:
                    out.append(ind + f"state {st} parallel {{")
                    out += body
                    for r in range(nreg):
                        out.append(ind + f"    state {REGION_NAMES.get((st, r), f'region{r + 1}')} {{")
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

    return ["    state def OrderLifecycle {"] + emit(None, 0, "        ") + ["    }"]


# ---------- contracts ----------
def parse_contracts(ct_text):
    ops = []
    for m in re.finditer(r"^operation\s+(\w+)\((.*?)\)(?:\s*:\s*(\S+))?\n(.*?)^end", ct_text, re.S | re.M):
        body = m.group(4)
        pre = re.findall(r"^\s*pre\s+(\w+):\s*(.+)$", body, re.M)
        post = re.findall(r"^\s*post\s+(\w+):\s*(.+)$", body, re.M)
        ops.append({"name": m.group(1), "params": m.group(2), "result": m.group(3) or "",
                    "pre": pre, "post": post, "effect": "effect:" in body})
    return ops


def contract_to_sysml(op):
    out = [f"    action def {op['name'][0].upper() + op['name'][1:]} {{"]
    for prm in re.split(r",\s*(?![^()]*\))", op["params"]):
        if ":" in prm:
            n, t = [x.strip() for x in prm.split(":", 1)]
            t = "OrderItem[1..*]" if t.startswith("Sequence(Tuple") else t
            out.append(f"        in {n} : {t};")
    if op["result"]:
        out.append(f"        out result : {op['result']};")
    for n, e in op["pre"]:
        out.append(f"        assert constraint {n} {{ {ocl_to_sysml(e)} }}  // pre; check")
    for n, e in op["post"]:
        if "@pre" in e or "oclIsNew" in e:
            out.append(f"        // NOT CARRIED OVER post {n}: @pre/oclIsNew — no direct counterpart, a decision")
        else:
            out.append(f"        // post {n}: {{ {ocl_to_sysml(e)} }} — the analyst chooses the place (after the action)")
    out.append("    }")
    return out


def to_sysml(model, roles, ocl):
    C, out = model["classes"], ["package Delivery {", "    private import ScalarValues::*;", ""]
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
            note = "  // derived (/): the expression is the analyst's decision" if der else ""
            out.append(f"        attribute {a} : {PRIM.get(t, t).split('::')[-1]}{mult(m)}{dflt};{note}")
        for s in model["assocs"]:
            for me, other, m_other, side in ((s["a"], s["b"], s["mb"], 1), (s["b"], s["a"], s["ma"], 0)):
                if me != name:
                    continue
                r = roles.get((s["a"], s["b"]))
                role = r[side] if r else other[0].lower() + other[1:]
                if s["kind"] == "comp" and side == 1:
                    out.append(f"        part {role} : {other}{mult(m_other)};  // composition \"{s['name']}\"")
                else:
                    out.append(f"        ref part {role} : {other}{mult(m_other)};  // \"{s['name']}\"")
        for o in ocl:
            if o["kind"] == "inv" and o["context"] == name:
                if o["status"] == "auto":
                    out.append(f"        assert constraint {o['name']} {{ {ocl_to_sysml(o['body'])} }}  // check")
                else:
                    out.append(f"        // NOT CARRIED OVER {o['name']}: {o['why']}")
        out.append("    }")
    trans, acts, _, parent, region_of = parse_states(STATES.read_text(encoding="utf-8"))
    out.append("")
    out += states_to_sysml(trans, acts, parent, region_of)
    for op in parse_contracts(CONTRACTS.read_text(encoding="utf-8") if CONTRACTS.exists() else ""):
        out.append("")
        out += contract_to_sysml(op)
    out.append("}")
    return "\n".join(out) + "\n"


# ---------- coverage accounting ----------
def coverage(model, ocl, states_text, ct_text):
    C = model["classes"]
    rows = [
        ("classes → part def", sum(c["kind"] == "class" for c in C.values()), "auto"),
        ("data types → attribute def", sum(c["kind"] == "datatype" for c in C.values()), "auto"),
        ("enumerations → enum def", sum(c["kind"] == "enum" for c in C.values()), "auto"),
        ("attributes", sum(not d for c in C.values() for *_, d in c["attrs"]), "auto"),
        ("derived attributes", sum(d for c in C.values() for *_, d in c["attrs"]), "manual"),
        ("compositions → part", sum(a["kind"] == "comp" for a in model["assocs"]), "auto"),
        ("associations → ref part ×2", sum(a["kind"] == "assoc" for a in model["assocs"]), "auto*"),
        ("OCL init → default", sum(o["kind"] == "init" for o in ocl), "auto"),
        ("OCL inv (syntactically)", sum(o["kind"] == "inv" and o["status"] == "auto" for o in ocl), "auto*"),
        ("OCL inv/def (decision)", sum(o["status"] == "manual" for o in ocl), "manual"),
    ]
    trans, acts, regions, _, _ = parse_states(states_text)
    cls = collections.Counter(classify_transition(t)[0] for t in trans)
    for st in ("auto", "auto*", "manual"):
        rows.append((f"transitions of machine v6 ({st})", cls.get(st, 0), st))
    nact = sum(1 for L in acts.values() for k, _ in L if k != "defer")
    ndef = sum(1 for L in acts.values() for k, _ in L if k == "defer")
    rows.append(("entry/exit actions of states", nact, "auto"))
    rows.append(("deferred events (defer)", ndef, "lost"))
    rows.append(("orthogonal regions → parallel", 1 if regions else 0, "auto*"))
    ops = parse_contracts(ct_text)
    rows.append(("contract operations → action def", len(ops), "auto"))
    rows.append(("preconditions pre → assert constraint", sum(len(o["pre"]) for o in ops), "auto*"))
    npost = sum(len(o["post"]) for o in ops)
    nlost = sum(1 for o in ops for _, e in o["post"] if "@pre" in e or "oclIsNew" in e)
    rows.append(("postconditions post (without @pre)", npost - nlost, "manual"))
    rows.append(("postconditions with @pre / oclIsNew", nlost, "lost"))
    rows.append(("operation effects (effect language)", sum(o["effect"] for o in ops), "manual"))
    return [{"construct": r[0], "count": r[1], "status": r[2]} for r in rows]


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
        print("written", OUT / "domain_v6.sysml")
    elif cmd == "report":
        rows = coverage(model, ocl, st, ct)
        (OUT / "coverage.json").write_text(json.dumps({"rows": rows, "ocl": ocl}, ensure_ascii=False, indent=1),
                                           encoding="utf-8")
        for r in rows:
            print(f"{r['construct']:<36} {r['count']:>4}  {r['status']}")
        tot = collections.Counter()
        for r in rows:
            tot[r["status"]] += r["count"]
        print("totals:", dict(tot), "all", sum(tot.values()))
        print("auto — by a rule, no decisions; auto* — by a rule, the analyst checks the semantics; manual — a decision; lost — no counterpart")
    elif cmd == "llm":
        # Skeleton: the prompt is prepared but not sent (see p91/pipeline_demo.py: ask()).
        prompt = ("Translate the domain model (PlantUML, UML 2.5.1) and the OCL constraints into SysML v2 textual "
                  "notation. Return one code block with a package.\n\n" + DOMAIN.read_text(encoding="utf-8")
                  + "\n\n" + OCL.read_text(encoding="utf-8"))
        (OUT / "llm_prompt.txt").write_text(prompt, encoding="utf-8")
        print("prompt written to out/llm_prompt.txt;", "the skeleton does not run the LLM"
              if "--dry-run" in sys.argv else "TODO: call Ollama localhost:11434 (qwen3:14b), t=0 seed 1; t=0.7 seeds 2, 3")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()

"""Checking system sequence diagrams (SSD) and contracts of system operations (section 6.2).

Static rules of SSDs (SQ1–SQ10) — against the use case model and the use case specifications;
static rules of contracts (CO1–CO4) — against the domain model and the state machine;
dynamic rules (CO5–CO8) — execution of scenarios: every step calls a system operation, the preconditions are
checked, the effect is applied (creation/destruction of instances, forming/breaking of links, changes of
attributes), then the postconditions (with @pre), the multiplicities of the model, the OCL invariants, the match
of the state change with a transition of the state machine and (section 7.2) the frame of the operation — the
"changes:" section of the contract (rule CO10).

Run (example):
  python -I tools/ssd_check.py --model D.puml --sm SM.puml --ocl X.ocl --uc UC.puml \
      --specs specs.md --contracts c.ct --ssd s1.puml s2.puml --scenario sc1.json --json out.json
"""
import argparse
import copy
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from model_evolution import parse_domain, parse_sm  # noqa: E402
from ocl_mini import Evaluator, OclError, Ref, names_in, parse as ocl_parse  # noqa: E402

W = r"[^\W\d][\wʼ]*"
UI_WORDS = ["click", "press", "button", "screen", "form", "page", "menu", "enter", "field", "submit"]
OUTPUT_WORDS = ["show", "notif", "send", "display", "print", "inform"]
ID_PREFIX = {"OrderItem": "item", "Delivery": "dlv"}   # prefixes of generated object ids
PRIM = {"Integer", "Real", "String", "Boolean"}


def upper(m):
    m = m.split("..")[-1].strip()
    return 10 ** 9 if m in ("*", "n") else int(m)


def lower(m):
    m = m.split("..")[0].strip()
    return 0 if m == "*" else int(m)


# ----------------------------------------------------------------------------- model
class Model:
    def __init__(self, dom, roles):
        self.d = dom
        self.roles = {}      # (class, role) -> (association index, direction 'ab'|'ba', multiplicity of the target end, target class)
        self.assoc_of = []   # list of associations with role names
        for line in roles:
            m = re.match(r"(" + W + r")\s*--\s*(" + W + r")\s*:\s*(" + W + r")\s*/\s*(" + W + r")", line)
            if not m:
                raise SystemExit(f"Invalid line of roles: {line}")
            a, b, ra, rb = m.groups()
            idx = next((i for i, x in enumerate(dom["assocs"]) if {x["a"], x["b"]} == {a, b}), None)
            if idx is None:
                raise SystemExit(f"The model has no association {a} -- {b}")
            x = dom["assocs"][idx]
            if x["a"] != a:      # normalise the order to that of the model
                a, b, ra, rb = b, a, rb, ra
            self.roles[(b, ra)] = (idx, "ba", x["ma"], a)
            self.roles[(a, rb)] = (idx, "ab", x["mb"], b)
            self.assoc_of.append((idx, a, b, ra, rb))
        self.derive = {}
        self.defs = set()
        self.invs = []

    def attrs(self, cls):
        return self.d["classes"].get(cls, {})

    def has_feature(self, name):
        return (any(name in a for a in self.d["classes"].values()) or any(r == name for (_, r) in self.roles)
                or any(n == name for (_, n) in self.defs))

    def feature_of(self, cls, name):
        if name in self.attrs(cls):
            return "attr"
        if (cls, name) in self.roles:
            return "role"
        return None


def load_ocl(path, model):
    txt = Path(path).read_text(encoding="utf-8")
    txt = "\n".join(re.sub(r"--.*", "", ln) for ln in txt.splitlines())
    txt = re.sub(r"\b(end)?package\b[^\n]*", "", txt)
    for blk in re.split(r"\bcontext\b", txt)[1:]:
        hm = re.match(r"\s*(" + W + r")(?:::(" + W + r"))?(\([^)]*\))?", blk)
        cls, feat, op = hm.group(1), hm.group(2), hm.group(3)
        parts = re.split(r"\b(inv\s+" + W + r"\s*:|derive\s*:|init\s*:|pre\s*:|post\s*:|body\s*:|def\s*:)", blk[hm.end():])
        for i in range(1, len(parts), 2):
            kw, body = parts[i], parts[i + 1].strip()
            if kw.startswith("inv") and not op:
                model.invs.append((cls, kw[3:].strip(" :"), ocl_parse(body), body))
            elif kw.startswith("derive") and feat:
                model.derive[(cls, feat)] = ocl_parse(body)
            elif kw.startswith("def"):          # OCL definition: "name : Type = expression" (section 7.2)
                dm = re.match(r"(" + W + r")\s*:\s*[^=]+=\s*(.*)$", body, re.S)
                model.derive[(cls, dm.group(1))] = ocl_parse(dm.group(2))
                model.defs.add((cls, dm.group(1)))


# ----------------------------------------------------------------------------- object snapshot
class World:
    def __init__(self, model, snap, clock, step_min):
        self.m = model
        self.objs = {}
        self.links = set()
        self.new = set()
        self.pre = None
        self.clock = dt.datetime.fromisoformat(clock)
        self.step = step_min
        self.counter = {"number": 0, "code": 0, "object": 0}
        for oid, o in snap.get("objects", {}).items():
            o = dict(o)
            self.objs[oid] = {"cls": o.pop("class"), "attrs": o}
        for a, role, b in snap.get("links", []):
            self.link(Ref(a), role, Ref(b))

    # --- helpers
    def cls_of(self, r):
        return self.objs[r.oid]["cls"]

    def snapshot(self):
        w = copy.copy(self)
        w.objs = copy.deepcopy(self.objs)
        w.links = set(self.links)
        w.pre = None
        return w

    def _role(self, r, role):
        cls = self.cls_of(r)
        key = (cls, role)
        if key not in self.m.roles:
            raise OclError(f"class {cls} has no role \"{role}\"")
        return self.m.roles[key]

    def targets(self, r, role):
        idx, d, mult, tcls = self._role(r, role)
        if d == "ab":
            return [Ref(b) for (i, a, b) in sorted(self.links) if i == idx and a == r.oid]
        return [Ref(a) for (i, a, b) in sorted(self.links) if i == idx and b == r.oid]

    def link(self, r, role, t):
        idx, d, mult, tcls = self._role(r, role)
        if self.cls_of(t) != tcls:
            raise OclError(f"role \"{role}\" expects {tcls}, got {self.cls_of(t)}")
        self.links.add((idx, r.oid, t.oid) if d == "ab" else (idx, t.oid, r.oid))

    def unlink(self, r, role, t=None):
        idx, d, mult, tcls = self._role(r, role)
        for (i, a, b) in list(self.links):
            if i != idx:
                continue
            mine, other = (a, b) if d == "ab" else (b, a)
            if mine == r.oid and (t is None or other == t.oid):
                self.links.discard((i, a, b))

    # --- interface for Evaluator
    def nav(self, r, name, pre):
        w = self.pre if (pre and self.pre is not None) else self
        if r.oid not in w.objs:
            return None
        cls = w.cls_of(r)
        if (cls, name) in w.m.defs:
            return Evaluator(w).ev(w.m.derive[(cls, name)], {"self": r})
        if name in w.m.attrs(cls):
            if (cls, name) in w.m.derive:
                return Evaluator(w).ev(w.m.derive[(cls, name)], {"self": r})
            return w.objs[r.oid]["attrs"].get(name)
        if (cls, name) in w.m.roles:
            ts = w.targets(r, name)
            return ts if upper(w.m.roles[(cls, name)][2]) > 1 else (ts[0] if ts else None)
        raise OclError(f"class {cls} has no attribute or role \"{name}\"")

    def all_instances(self, cls, pre=False):
        w = self.pre if (pre and self.pre is not None) else self
        if cls not in w.m.d["classes"]:
            raise OclError(f"class \"{cls}\" is absent from the model")
        return [Ref(o) for o in sorted(w.objs) if w.objs[o]["cls"] == cls]

    def is_new(self, r):
        return isinstance(r, Ref) and r.oid in self.new

    def enum_ok(self, e, lit):
        return lit in self.m.d["enums"].get(e, [])

    def fn(self, name, args):
        if name == "now":
            return {"value": self.clock.strftime("%Y-%m-%dT%H:%M")}
        if name == "inMinutes":
            return {"value": (self.clock + dt.timedelta(minutes=args[0])).strftime("%Y-%m-%dT%H:%M")}
        if name == "money":                      # a value of the data type Money in the effect language (section 7.2)
            return {"amount": args[0], "currency": args[1]}
        if name == "newNumber":
            self.counter["number"] += 1
            return f"O-{self.counter['number']:04d}"
        if name == "newCode":
            self.counter["code"] += 1
            return {"value": f"{(4821 + 1379 * self.counter['code']) % 10000:04d}"}
        raise OclError(f"unknown function {name}()")

    def create(self, cls):
        if cls not in self.m.d["classes"] or cls in self.m.d["datatypes"]:
            raise OclError(f"class \"{cls}\" is absent from the model (or is a data type)")
        pref = ID_PREFIX.get(cls, cls[:3].lower())
        self.counter[pref] = self.counter.get(pref, 0) + 1
        oid = f"{pref}{self.counter[pref]}"
        self.objs[oid] = {"cls": cls, "attrs": {}}
        self.new.add(oid)
        return Ref(oid)

    def delete(self, r):
        self.links = {(i, a, b) for (i, a, b) in self.links if r.oid not in (a, b)}
        del self.objs[r.oid]


# ----------------------------------------------------------------------------- contracts
class Contract:
    def __init__(self, name, params, rtype, line):
        self.name, self.params, self.rtype, self.line = name, params, rtype, line
        self.uc, self.reqs, self.event, self.actor, self.changes = "", "", "", "", ""
        self.pre, self.post = [], []   # (name, AST, text, line)
        self.effect = []               # tree of actions: (line, text, children)


def split_top(s, sep=","):
    out, depth, cur = [], 0, ""
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == sep and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur)
    return [x.strip() for x in out]


def parse_contracts(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    roles, contracts, errors = [], [], []
    i = 0
    while i < len(lines):
        raw = re.sub(r"\s--\s.*$|^--.*$", "", lines[i]).rstrip()
        s = raw.strip()
        if s == "roles:":
            i += 1
            while lines[i].strip() != "end":
                t = lines[i].strip()
                if t and not t.startswith("--"):
                    roles.append(t)
                i += 1
        elif s.startswith("operation "):
            m = re.match(r"operation\s+(" + W + r")\s*\((.*)\)\s*(?::\s*(" + W + r"))?\s*$", s)
            if not m:
                errors.append((i + 1, "cannot parse the header of the operation"))
                i += 1
                continue
            params = []
            for p in split_top(m.group(2)):
                pn, _, pt = p.partition(":")
                params.append((pn.strip(), pt.strip()))
            c = Contract(m.group(1), params, m.group(3), i + 1)
            i += 1
            stack = []
            while i < len(lines) and lines[i].strip() != "end":
                raw = re.sub(r"\s--\s.*$|^\s*--.*$", "", lines[i]).rstrip()
                t = raw.strip()
                ind = len(raw) - len(raw.lstrip())
                if not t:
                    i += 1
                    continue
                kv = re.match(r"(use case|requirements|event|actor|changes)\s*:\s*(.*)", t)
                pp = re.match(r"(pre|post)\s+(" + W + r")\s*:\s*(.*)", t)
                if kv and ind <= 2:
                    setattr(c, {"use case": "uc", "requirements": "reqs", "event": "event", "actor": "actor", "changes": "changes"}[kv.group(1)],
                            kv.group(2).strip())
                    stack = []
                elif pp and ind <= 2:
                    try:
                        ast = ocl_parse(pp.group(3))
                    except OclError as e:
                        errors.append((i + 1, f"OCL syntax: {e}"))
                        ast = None
                    (c.pre if pp.group(1) == "pre" else c.post).append((pp.group(2), ast, pp.group(3), i + 1))
                    stack = []
                elif t == "effect:":
                    stack = [(ind, c.effect)]
                elif stack:
                    while stack and ind <= stack[-1][0]:
                        stack.pop()
                    if not stack:
                        errors.append((i + 1, f"a line outside the effect block: \"{t}\""))
                    else:
                        node = (i + 1, t, [])
                        stack[-1][1].append(node)
                        if t.endswith(":"):
                            stack.append((ind, node[2]))
                else:
                    errors.append((i + 1, f"unrecognised line of a contract: \"{t}\""))
                i += 1
            contracts.append(c)
        elif s:
            errors.append((i + 1, f"unrecognised line: \"{s}\""))
        i += 1
    return roles, contracts, errors


ACT = [
    ("create", re.compile(r"create\s+(" + W + r")\s*:\s*(" + W + r")$")),
    ("delete", re.compile(r"destroy\s+(.+)$")),
    ("set", re.compile(r"set\s+(" + W + r")\.(" + W + r")\s*:=\s*(.+)$")),
    ("link", re.compile(r"link\s+(" + W + r")\.(" + W + r")\s*(:=|\+=)\s*(.+)$")),
    ("unlink", re.compile(r"unlink\s+(" + W + r")\.(" + W + r")(?:\s*-=\s*(.+))?$")),
    ("let", re.compile(r"let\s+(" + W + r")\s*:=\s*(.+)$")),
    ("for", re.compile(r"for\s+(" + W + r")\s+in\s+(.+):$")),
    ("if", re.compile(r"if\s+(.+):$")),
    ("result", re.compile(r"result\s*:=\s*(.+)$")),
]


def classify(text):
    for k, rx in ACT:
        m = rx.match(text)
        if m:
            return k, m.groups()
    return None, None


# ----------------------------------------------------------------------------- static checks of contracts
def static_contracts(model, sm, contracts, findings, fname):
    def add(rule, line, msg, sev="error"):
        findings.append({"rule": rule, "file": fname, "line": line, "severity": sev, "message": msg})

    dom = model.d
    for c in contracts:
        types = {}
        for pn, pt in c.params:
            types[pn] = pt
            base = re.sub(r"^(Sequence|Set|Bag)\((.*)\)$", r"\2", pt)
            if not base.startswith("Tuple") and base not in dom["classes"] and base not in dom["enums"] and base not in PRIM:
                add("CO1", c.line, f"{c.name}: the parameter type \"{pn} : {pt}\" is absent from the model")
        if c.changes == "none":
            if c.effect:
                add("CO2", c.line, f"{c.name}: \"changes: none\" is declared, but there is an effect")
        elif not c.post:
            add("CO2", c.line, f"{c.name}: a contract without postconditions — the change of the system state is not defined")
        exprs = [(n, a, ln) for (n, a, _, ln) in c.pre + c.post if a is not None]

        set_status, created, sets, links, link_pairs, conds = [], {}, {}, {}, [], []

        def walk(nodes):
            for (ln, t, kids) in nodes:
                k, g = classify(t)
                if k is None:
                    if any(w in t.lower() for w in OUTPUT_WORDS):
                        add("CO2", ln, f"{c.name}: \"{t}\" — output of information to an actor is not a change of state; "
                                       f"it belongs to the reply message of the SSD")
                    else:
                        add("CO1", ln, f"{c.name}: unrecognised action of the effect \"{t}\"")
                    continue
                try:
                    if k == "create":
                        types[g[0]] = g[1]
                        created[g[0]] = (g[1], ln)
                        if g[1] not in dom["classes"]:
                            add("CO1", ln, f"{c.name}: class \"{g[1]}\" is absent from the model")
                    elif k == "set":
                        exprs.append(("effect", ocl_parse(g[2]), ln))
                        cls = types.get(g[0])
                        sets.setdefault(g[0], set()).add(g[1])
                        if cls in dom["classes"] and g[1] not in model.attrs(cls):
                            add("CO1", ln, f"{c.name}: class {cls} has no attribute \"{g[1]}\"")
                        elif cls in dom["classes"] and model.attrs(cls)[g[1]]["derived"]:
                            add("CO2", ln, f"{c.name}: \"{t}\" — the derived attribute /{g[1]} is computed, "
                                           f"not set by an effect (section 7.2)")
                        if g[1] == "status":
                            lit = re.match(r"(" + W + r")::(" + W + r")", g[2])
                            set_status.append((g[0], lit.group(2) if lit else None, ln))
                    elif k == "link":
                        exprs.append(("effect", ocl_parse(g[3]), ln))
                        cls = types.get(g[0])
                        links.setdefault(g[0], set()).add(g[1])
                        link_pairs.append((g[0], g[1], g[3].strip()))
                        if cls in dom["classes"] and (cls, g[1]) not in model.roles:
                            add("CO1", ln, f"{c.name}: class {cls} has no role \"{g[1]}\"")
                    elif k == "unlink":
                        cls = types.get(g[0])
                        if cls in dom["classes"] and (cls, g[1]) not in model.roles:
                            add("CO1", ln, f"{c.name}: class {cls} has no role \"{g[1]}\"")
                    elif k in ("let", "result", "if", "delete"):
                        exprs.append(("effect", ocl_parse(g[-1]), ln))
                        if k == "if":
                            conds.append((ln, g[0]))
                    elif k == "for":
                        exprs.append(("effect", ocl_parse(g[1]), ln))
                        types[g[0]] = None
                except OclError as e:
                    add("CO1", ln, f"{c.name}: syntax of an expression: {e}")
                walk(kids)

        walk(c.effect)
        # CO9 — a parameter used neither in the conditions nor in the effect
        used_txt = " ".join(t for (_, _, t, _) in c.pre + c.post)
        def texts(nodes):
            return " ".join(t + " " + texts(k) for (_, t, k) in nodes)
        used_txt += " " + texts(c.effect)
        for pn, pt in c.params:
            if not re.search(r"(?<![\wʼ])" + re.escape(pn) + r"(?![\wʼ])", used_txt):
                add("CO9", c.line, f"{c.name}: parameter \"{pn}\" is used neither in the conditions nor in the effect — "
                                   f"the information passed by the actor is lost", "warning")
        # CO1 — names in expressions
        for (n, a, ln) in exprs:
            for kind, nm in names_in(a):
                if kind == "nav" and not model.has_feature(nm):
                    add("CO1", ln, f"{c.name}: \"{nm}\" is not an attribute or a role of any class of the model")
                elif kind == "enum":
                    e, lit = nm.split("::")
                    if lit not in dom["enums"].get(e, []):
                        add("CO1", ln, f"{c.name}: literal {nm} is absent from the model")
                elif kind == "class" and nm not in dom["classes"]:
                    add("CO1", ln, f"{c.name}: class \"{nm}\" is absent from the model")
        # CO3 — completeness of creation: mandatory attributes and association ends
        for var, (cls, ln) in created.items():
            for an, a in model.attrs(cls).items():
                if not a["derived"] and lower(a["mult"]) >= 1 and an not in sets.get(var, set()):
                    add("CO3", ln, f"{c.name}: new instance {var} : {cls} — mandatory "
                                   f"attribute \"{an}\" [{a['mult']}] not set")
            for (k_cls, role), (idx, d, mult, tcls) in model.roles.items():
                if k_cls == cls and lower(mult) >= 1 and role not in links.get(var, set()):
                    # the link may be formed from the opposite end: "link y.r += var"
                    back = any(t == var and (types.get(y), r) in model.roles and model.roles[(types.get(y), r)][0] == idx
                               for (y, r, t) in link_pairs)
                    if not back:
                        add("CO3", ln, f"{c.name}: new instance {var} : {cls} — mandatory link "
                                       f"\"{role}\" to {tcls} [{mult}] not created")
        # CO4 — change of state and the state machine
        pre_txt = " ".join(t for (_, _, t, _) in c.pre)
        cond_txt = pre_txt + " " + " ".join(t for (_, t) in conds)
        for var, lit, ln in set_status:
            if not c.event:
                add("CO4", ln, f"{c.name}: changes the status to \"{lit}\" but gives no event of the state machine")
                continue
            trs = [t for t in sm["transitions"] if t["event"] == c.event]
            if not trs:
                add("CO4", ln, f"{c.name}: event \"{c.event}\" is absent from the state machine")
                continue
            to = [t for t in trs if t["dst"] == lit]
            if not to:
                add("CO4", ln, f"{c.name}: the state machine has no transition on \"{c.event}\" to the state \"{lit}\" "
                               f"(there are: {', '.join(sorted({t['dst'] for t in trs}))})")
                continue
            srcs = {t["src"] for t in to}
            allowed = set(re.findall(r"status\s*=\s*" + W + r"::(" + W + r")", pre_txt))
            if "[*]" in srcs:
                continue
            if not allowed:
                add("CO4", c.line, f"{c.name}: the preconditions do not restrict the state; the state machine allows \"{c.event}\" → \"{lit}\" "
                                   f"only from states {', '.join(sorted(srcs))}")
            elif allowed - srcs:
                add("CO4", c.line, f"{c.name}: a precondition allows states {', '.join(sorted(allowed - srcs))}, "
                                   f"from which the state machine has no transition \"{c.event}\" → \"{lit}\"")
            for t in to:
                if t["guard"] and t["src"] in (allowed or srcs):
                    gv = re.findall(W, t["guard"])
                    gattr = [g for g in gv if model.has_feature(g)]
                    if gattr and not any(g in cond_txt for g in gattr):
                        add("CO4", c.line, f"{c.name}: the transition {t['src']} → {lit} has the guard "
                                           f"[{t['guard']}] not reflected in the preconditions", "warning")


# ----------------------------------------------------------------------------- SSD
class Frag:
    def __init__(self, kind, guard, line):
        self.kind, self.guard, self.line = kind, guard, line
        self.operands = [(guard, [])]


def parse_ssd(path):
    d = {"file": Path(path).name, "parts": {}, "msgs": [], "frags": [], "uc": None, "excluded": {},
         "root": [], "refs": []}
    stack = [d["root"]]
    fstack = []
    for no, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        s = line.strip()
        cm = re.match(r"'\s*use case\s*:\s*(UC\d+(?:\s*,\s*UC\d+)*)", s)
        if cm:
            d["uc"] = [u.strip() for u in cm.group(1).split(",")]
            continue
        ex = re.match(r"'\s*outside the SSD\s*:\s*(\S+?)\s*[—-]\s*(.*)", s)
        if ex:
            d["excluded"][ex.group(1)] = ex.group(2)
            continue
        if not s or s.startswith("'") or s.startswith("@") or s.startswith("skinparam") or s.startswith("hide"):
            continue
        p = re.match(r"(actor|participant|boundary|control|entity|database|collections|queue)\s+"
                     r"(?:\"([^\"]+)\"|(\S+))(?:\s+as\s+(\S+))?\s*(<<\s*([^>]+?)\s*>>)?", s)
        if p:
            name = p.group(2) or p.group(3)
            alias = p.group(4) or name
            d["parts"][alias] = {"kind": p.group(1), "name": name.lstrip(":"), "st": (p.group(6) or "").strip(),
                                 "line": no}
            continue
        f = re.match(r"(alt|opt|loop|break|par|critical|group|neg)\b\s*(.*)", s)
        if f:
            fr = Frag(f.group(1), f.group(2).strip(), no)
            d["frags"].append(fr)
            stack[-1].append(("frag", fr))
            fstack.append(fr)
            stack.append(fr.operands[0][1])
            continue
        if re.match(r"else\b", s) and fstack:
            fr = fstack[-1]
            stack.pop()
            fr.operands.append((s[4:].strip(), []))
            stack.append(fr.operands[-1][1])
            continue
        if s == "end" and fstack:
            fstack.pop()
            stack.pop()
            continue
        r = re.match(r"ref\s+over\s+(.+?)\s*:\s*(.+)", s)
        if r:
            d["refs"].append((r.group(2), no))
            continue
        m = re.match(r"(\[|\S+?)\s*(->>|-->|->|<--|<-)\s*(\]|[^\s:]+)\s*:\s*(.*)$", s)
        if m:
            src, arrow, dst, label = m.groups()
            if arrow.startswith("<"):
                src, dst = dst, src
                arrow = "-->" if arrow == "<--" else "->"
            mm = re.match(r"(" + W + r")\s*(?:\((.*)\))?", label.strip())
            msg = {"src": src, "dst": dst, "arrow": arrow, "label": label.strip(), "line": no,
                   "op": mm.group(1) if mm else label.strip(),
                   "args": split_top(mm.group(2)) if mm and mm.group(2) is not None else []}
            d["msgs"].append(msg)
            stack[-1].append(("msg", msg))
    return d


def system_alias(d):
    sys_ = [a for a, p in d["parts"].items() if p["st"].lower() in ("system",)]
    return sys_


def traces(items, sysa, limit=200):
    """The set of traces of system operations (messages to the system) — semantics of UML interactions: sequential
    composition; alt — union of operands; opt — 0 or 1 time; loop — 0, 1 or 2 times; break — the operand and stop."""
    res = [((), False)]
    for kind, x in items:
        if kind == "msg":
            if x["dst"] in sysa and x["arrow"] != "-->":
                res = [(t + (x["op"],), e) if not e else (t, e) for t, e in res]
            continue
        fr = x
        bodies = [traces(ops, sysa, limit) for _, ops in fr.operands]
        if fr.kind == "alt":
            opts = [b for body in bodies for b in body]
            has_else = any(not g.strip("[] ") or g.strip("[] ") == "else" for g, _ in fr.operands[1:])
            if not has_else:          # no guard is true — the fragment is skipped
                opts = [((), False)] + opts
        elif fr.kind == "opt":
            opts = [((), False)] + bodies[0]
        elif fr.kind == "loop":
            b = bodies[0]
            opts = [((), False)] + b + [(t1 + t2, e2) for t1, e1 in b for t2, e2 in b if not e1]
        elif fr.kind == "break":
            opts = [((), False)] + [(t, True) for t, _ in bodies[0]]
        else:
            opts = [b for body in bodies for b in body]
        new = []
        for t, e in res:
            if e:
                new.append((t, e))
                continue
            for t2, e2 in opts:
                new.append((t + t2, e2))
        res = list(dict.fromkeys(new))[:limit]
    return res


def parse_specs(path):
    specs = {}
    cur = None
    in_ext = False
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        h = re.match(r"#\s+(UC\d+)\s+(.*)", line)
        if h:
            cur = h.group(1)
            specs[cur] = {"title": h.group(2), "ext": [], "actor": "", "steps": []}
            in_ext = False
            continue
        if not cur:
            continue
        a = re.match(r"Primary actor:\s*(.*)", line)
        if a:
            specs[cur]["actor"] = a.group(1).strip()
        if line.startswith("Extensions:"):
            in_ext = True
            continue
        if line.startswith("Requirements:"):
            in_ext = False
        st = re.match(r"(\d+)\.\s+(.*)", line)
        if st and not in_ext:
            specs[cur]["steps"].append((st.group(1), st.group(2)))
        e = re.match(r"(\*?\d*[a-z])\.\s+(.*)", line)
        if e and in_ext:
            specs[cur]["ext"].append((e.group(1), e.group(2)))
    return specs


def uc_actors(paths):
    acts = set()
    for p in paths:
        for line in Path(p).read_text(encoding="utf-8").splitlines():
            m = re.match(r"\s*actor\s+(?:\"([^\"]+)\"|(\S+))", line)
            if m:
                acts.add((m.group(1) or m.group(2)).replace("\\n", " "))
    return acts


def check_ssd(d, contracts, actors, specs, findings):
    def add(rule, line, msg, sev="error"):
        findings.append({"rule": rule, "file": d["file"], "line": line, "severity": sev, "message": msg})

    sysa = system_alias(d)
    if len(sysa) != 1:
        add("SQ1", 1, f"exactly one lifeline with the stereotype \"system\" is expected, found {len(sysa)}")
    for a, p in d["parts"].items():
        if a in sysa:
            continue
        if p["kind"] != "actor":
            add("SQ2", p["line"], f"lifeline \"{p['name']}\" ({p['kind']}) is an internal element of the system; "
                                  f"an SSD treats the system as a black box")
        elif actors and p["name"] not in actors:
            add("SQ3", p["line"], f"actor \"{p['name']}\" is absent from the use case model")
    cmap = {c.name: c for c in contracts}
    seen, called = set(), set()
    for m in d["msgs"]:
        to_sys, from_sys = m["dst"] in sysa, m["src"] in sysa
        if from_sys and m["dst"] in d["parts"] and m["arrow"] != "-->":
            called.add(m["dst"])
        if to_sys and m["arrow"] == "-->" and m["src"] not in called:
            add("SQ9", m["line"], f"\"{m['label']}\": a reply (dashed) from an actor to the system — "
                                  f"an input event must be a call or a signal")
        if to_sys and m["arrow"] != "-->":
            seen.add(m["op"])
            toks = [t.lower() for t in re.findall(r"[A-Z]?[a-z]+", m["op"])]
            if any(t.startswith(w) for t in toks for w in UI_WORDS):
                add("SQ5", m["line"], f"\"{m['op']}\" — the name describes an action in the interface, not the intent of the actor")
            c = cmap.get(m["op"])
            if not c:
                add("SQ4", m["line"], f"system operation \"{m['op']}\" has no contract")
            elif len(c.params) != len(m["args"]):
                add("SQ4", m["line"], f"\"{m['op']}\": {len(m['args'])} argument(s) in the SSD, {len(c.params)} in the contract")
            else:
                for a, (pn, _) in zip(m["args"], c.params):
                    if a != pn:
                        add("SQ4", m["line"], f"\"{m['op']}\": argument \"{a}\" does not match the contract parameter \"{pn}\"",
                            "warning")
        if not to_sys and not from_sys and m["src"] != "[" and m["dst"] != "]":
            add("SQ6", m["line"], f"\"{m['label']}\": the message between \"{m['src']}\" and \"{m['dst']}\" bypasses the system lifeline — "
                                  f"not a system event",
                "warning")
    for fr in d["frags"]:
        if fr.kind == "alt":
            for k, (g, _) in enumerate(fr.operands):
                last_else = k == len(fr.operands) - 1 and k > 0 and not g.strip("[] ")
                if not g.strip("[] ") and not last_else:
                    add("SQ7", fr.line, "an operand of an alt fragment without a guard")
    if not d["uc"]:
        add("SQ10", 1, "the SSD does not name its use case (comment \"' use case: UCn\")")
    elif specs is not None:
        guards = " ".join(g for fr in d["frags"] for g, _ in fr.operands)
        for uc in d["uc"]:
            sp = specs.get(uc)
            if not sp:
                add("SQ10", 1, f"use case {uc} has no specification — extensions cannot be verified", "warning")
                continue
            for eid, etxt in sp["ext"]:
                key = f"{uc}.{eid}" if len(d["uc"]) > 1 else eid
                if not re.search(r"(^|[\s\[(])" + re.escape(key) + r"($|[\s:\]),])", guards)                         and key not in d["excluded"]:
                    add("SQ8", 1, f"extension {uc} {eid} (\"{etxt[:60]}\") is neither shown by a fragment "
                                  f"nor explicitly excluded")
    return seen


# ----------------------------------------------------------------------------- execution of scenarios
def resolve(v, env):
    if isinstance(v, str) and v.startswith("@"):
        k = v[1:]
        if k in env:
            return env[k]
        return Ref(k)
    if isinstance(v, str) and "::" in v and re.fullmatch(W + "::" + W, v):
        return v.split("::")[1]
    if isinstance(v, list):
        return [resolve(x, env) for x in v]
    if isinstance(v, dict):
        return {k: resolve(x, env) for k, x in v.items()}
    return v


def _var(env, name):
    if name not in env:
        raise OclError(f"variable \"{name}\" is not defined in the effect")
    if not isinstance(env[name], Ref):
        raise OclError(f"variable \"{name}\" does not refer to an object (value {env[name]!r})")
    return env[name]


def run_effect(world, nodes, env, log):
    ev = Evaluator(world)
    for (ln, t, kids) in nodes:
        k, g = classify(t)
        if k == "create":
            env[g[0]] = world.create(g[1])
            log.append(f"created {env[g[0]]!r} : {g[1]}")
        elif k == "delete":
            r = ev.ev(ocl_parse(g[0]), env)
            world.delete(r)
            log.append(f"destroyed {r!r}")
        elif k == "set":
            obj = _var(env, g[0])
            if g[1] not in world.m.attrs(world.cls_of(obj)):
                raise OclError(f"class {world.cls_of(obj)} has no attribute \"{g[1]}\"")
            val = ev.ev(ocl_parse(g[2]), env)
            old = world.objs[obj.oid]["attrs"].get(g[1])
            world.objs[obj.oid]["attrs"][g[1]] = val
            if g[1] == "status":
                log.append(f"status {obj!r}: {old} → {val}")
        elif k == "link":
            obj = _var(env, g[0])
            val = ev.ev(ocl_parse(g[3]), env)
            if g[2] == ":=":
                world.unlink(obj, g[1])
            for x in (val if isinstance(val, list) else [val]):
                if x is not None:
                    world.link(obj, g[1], x)
        elif k == "unlink":
            obj = _var(env, g[0])
            if g[2]:
                val = ev.ev(ocl_parse(g[2]), env)
                for x in (val if isinstance(val, list) else [val]):
                    world.unlink(obj, g[1], x)
            else:
                world.unlink(obj, g[1])
        elif k == "let":
            env[g[0]] = ev.ev(ocl_parse(g[1]), env)
        elif k == "result":
            env["result"] = ev.ev(ocl_parse(g[0]), env)
        elif k == "for":
            for x in ev.as_coll(ev.ev(ocl_parse(g[1]), env)):
                env[g[0]] = x
                run_effect(world, kids, env, log)
        elif k == "if":
            if ev.ev(ocl_parse(g[0]), env):
                run_effect(world, kids, env, log)
        else:
            log.append(f"skipped an unrecognised action \"{t}\" (line {ln})")


def frame_violations(world, allowed):
    """Changes of state not covered by the frame of the operation. The frame is a set of "Class" (creation/destruction
    of objects of the class) and "Class.property" (changes of an attribute or of the links of a role of objects that
    existed before the operation)."""
    out, pre, m = [], world.pre, world.m
    for oid in sorted(pre.objs):
        if oid not in world.objs and pre.objs[oid]["cls"] not in allowed:
            out.append(f"destroyed {oid} : {pre.objs[oid]['cls']}")
    for oid in sorted(world.objs):
        cls = world.objs[oid]["cls"]
        if oid in world.new:
            if cls not in allowed:
                out.append(f"created {oid} : {cls}")
            continue
        a0, a1 = pre.objs[oid]["attrs"], world.objs[oid]["attrs"]
        for an in sorted(set(a0) | set(a1)):
            if a0.get(an) != a1.get(an) and f"{cls}.{an}" not in allowed:
                out.append(f"{oid}.{an}: {fmt_val(a0.get(an))} → {fmt_val(a1.get(an))}")
    for (i, a, b) in sorted(world.links ^ pre.links):
        if a in world.new or b in world.new:
            continue
        ends = [(k_cls, role) for (k_cls, role), (idx, d, _, _) in m.roles.items() if idx == i]
        ok = any(f"{k}.{r}" in allowed for (k, r) in ends)
        if not ok:
            names = "/".join(r for (_, r) in ends)
            out.append(f"link {a}–{b} ({names}) {'formed' if (i, a, b) in world.links else 'broken'}")
    return out


def check_multiplicities(world):
    out = []
    m = world.m
    for oid in sorted(world.objs):
        o = world.objs[oid]
        cls = o["cls"]
        for an, a in m.attrs(cls).items():
            if not a["derived"] and lower(a["mult"]) >= 1 and o["attrs"].get(an) is None:
                out.append(f"{oid} : {cls} — attribute \"{an}\" [{a['mult']}] has no value")
        for (k_cls, role), (idx, d, mult, tcls) in m.roles.items():
            if k_cls != cls:
                continue
            n = len(world.targets(Ref(oid), role))
            if n < lower(mult) or n > upper(mult):
                out.append(f"{oid} : {cls} — role \"{role}\": {n} link(s), multiplicity {mult}")
    return out


def check_invariants(world):
    out = []
    ev = Evaluator(world)
    for cls, name, ast, _ in world.m.invs:
        if cls in world.m.d["datatypes"]:
            vals = [(f"{oid}.{an}", o["attrs"].get(an)) for oid, o in sorted(world.objs.items())
                    for an, a in world.m.attrs(o["cls"]).items() if a["type"] == cls and o["attrs"].get(an) is not None]
            for where, v in vals:
                try:
                    if not ev.ev(ast, {"self": v}):
                        out.append(f"{name} violated for {where} = {v}")
                except OclError as e:
                    out.append(f"{name} cannot be evaluated for {where}: {e}")
            continue
        for r in world.all_instances(cls):
            try:
                if not ev.ev(ast, {"self": r}):
                    out.append(f"{name} violated for {r!r}")
            except OclError as e:
                out.append(f"{name} cannot be evaluated for {r!r}: {e}")
    return out


def fmt_val(v):
    if isinstance(v, dict):
        return v.get("value") or ", ".join(str(x) for x in v.values())
    if isinstance(v, float):
        return f"{v:.2f}"
    return str(v)


def to_object_puml(world, title, keep=None):
    """The snapshot as a PlantUML object diagram; new objects have the stereotype "new"."""
    out = [f"@startuml {title}", "skinparam monochrome true", "skinparam shadowing false",
           'skinparam defaultFontName "Arial"', "skinparam defaultFontSize 13", "hide circle"]
    ids = [o for o in sorted(world.objs) if keep is None or o in keep]
    for oid in ids:
        o = world.objs[oid]
        st = " <<new>>" if oid in world.new else ""
        out.append(f'object "{oid} : {o["cls"]}" as {oid}{st} {{')
        for an, a in world.m.attrs(o["cls"]).items():
            if a["derived"]:
                try:
                    v = Evaluator(world).ev(world.m.derive[(o["cls"], an)], {"self": Ref(oid)})
                    out.append(f"  /{an} = {fmt_val(v)}")
                except (OclError, KeyError):
                    pass
            elif an in o["attrs"]:
                out.append(f"  {an} = {fmt_val(o['attrs'][an])}")
        out.append("}")
    old = world.pre.links if world.pre is not None else world.links
    for (idx, a, b) in sorted(world.links):
        if a in ids and b in ids:
            _, ca, cb, ra, rb = next(x for x in world.m.assoc_of if x[0] == idx)
            arrow = "-[bold]-" if (idx, a, b) not in old else "--"
            out.append(f"{a} {arrow} {b} : {rb}")
    out.append("@enduml")
    return "\n".join(out) + "\n"


def run_scenario(path, model, sm, contracts, ssds, findings, base, dump=None):
    sc = json.loads(Path(path).read_text(encoding="utf-8"))
    name = Path(path).name
    snap = json.loads((Path(path).parent / sc["snapshot"]).read_text(encoding="utf-8"))
    world = World(model, snap, sc.get("clock", "2026-11-28T12:00"), sc.get("step_min", 5))
    cmap = {c.name: c for c in contracts}
    env_vars = {}
    rows = []

    def add(rule, step, msg, sev="error"):
        findings.append({"rule": rule, "file": name, "line": step, "severity": sev, "message": msg})

    inv0 = check_invariants(world) + check_multiplicities(world)
    for x in inv0:
        add("CO6", 0, f"initial snapshot: {x}")
    stepno = 0
    for seg in sc["segments"]:
        ops = tuple(st["op"] for st in seg["steps"])
        d = ssds.get(seg["ssd"])
        if d is None:
            add("SQ11", 0, f"SSD \"{seg['ssd']}\" was not passed for the check of traces")
        else:
            tr = traces(d["root"], system_alias(d))
            if ops not in {t for t, _ in tr}:
                add("SQ11", stepno + 1, f"the sequence {' → '.join(ops)} is not an admissible trace of {seg['ssd']}")
        for st in seg["steps"]:
            stepno += 1
            c = cmap.get(st["op"])
            row = {"step": stepno, "operation": st["op"], "ssd": seg["ssd"], "pre": "", "effect": "", "post": "",
                   "invariants": "", "state machine": "", "expected": st.get("expected", "success")}
            rows.append(row)
            if not c:
                add("CO7", stepno, f"operation \"{st['op']}\" has no contract — it cannot be executed")
                row["pre"] = "no contract"
                continue
            env = {pn: resolve(st["args"].get(pn), env_vars) for pn, _ in c.params}
            missing = [pn for pn, _ in c.params if pn not in st["args"]]
            if missing:
                add("CO7", stepno, f"{c.name}: the scenario does not give the arguments {', '.join(missing)}")
            ev = Evaluator(world)
            failed = []
            for pn, ast, txt, ln in c.pre:
                try:
                    if ast is None or not ev.ev(ast, env):
                        failed.append(pn)
                except OclError as e:
                    failed.append(pn)
                    add("CO1", stepno, f"{c.name} {pn}: {e}")
            exp = st.get("expected", "success")
            if failed:
                row["pre"] = "false: " + ", ".join(failed)
                if exp == "success":
                    add("CO7", stepno, f"{c.name}: preconditions {', '.join(failed)} do not hold in the main scenario")
                elif exp.startswith("rejected") and exp.split(":")[-1].strip() not in ("rejected", *failed):
                    add("CO7", stepno, f"{c.name}: rejection by {exp.split(':')[-1].strip()} was expected, "
                                       f"false are {', '.join(failed)}")
                world.clock += dt.timedelta(minutes=world.step)
                continue
            row["pre"] = "true"
            if exp.startswith("rejected"):
                add("CO7", stepno, f"{c.name}: a rejection was expected ({exp}), but all preconditions are true — "
                                   f"the contract does not reject the extension of the scenario")
            # status before
            status_before = {o: world.objs[o]["attrs"].get("status") for o in world.objs}
            world.pre = world.snapshot()
            world.new = set()
            log = []
            n_links0, n_objs0 = len(world.links), len(world.objs)
            try:
                run_effect(world, c.effect, env, log)
            except OclError as e:
                add("CO5", stepno, f"{c.name}: error while executing the effect: {e}")
                row["effect"] = "error"
                world.pre = None
                continue
            for pn, _ in c.params:
                env[pn + "@pre"] = env[pn]
            row["effect"] = (f"+{len(world.new)} objects, links {n_links0}→{len(world.links)}"
                            + (f", objects {n_objs0}→{len(world.objs)}" if len(world.objs) - len(world.new) != n_objs0 else ""))
            bad = []
            ev = Evaluator(world)
            for pn, ast, txt, ln in c.post:
                try:
                    if ast is None or not ev.ev(ast, env):
                        bad.append(pn)
                except OclError as e:
                    bad.append(pn)
                    add("CO5", stepno, f"{c.name} {pn}: {e}")
            if c.changes == "none":
                if world.objs != world.pre.objs or world.links != world.pre.links:
                    bad.append("N0_noChanges")
            elif c.changes:                      # frame of the operation (section 7.2): "changes: Class.property, Class, …"
                for x in frame_violations(world, {s.strip() for s in c.changes.split(",")}):
                    add("CO10", stepno, f"{c.name}: a change outside the frame — {x}")
            row["post"] = ("true" if c.post else "no changes") if not bad else "false: " + ", ".join(bad)
            if bad:
                add("CO5", stepno, f"{c.name}: the effect does not establish the postconditions {', '.join(bad)}")
            viol = check_multiplicities(world)
            invs = check_invariants(world)
            row["invariants"] = "yes" if not (viol or invs) else f"{len(viol) + len(invs)} viol."
            for x in viol:
                add("CO6", stepno, f"after {c.name}: {x}")
            for x in invs:
                add("CO6", stepno, f"after {c.name}: {x}")
            # state machine
            moves = []
            for o, before in status_before.items():
                if o in world.objs:
                    after = world.objs[o]["attrs"].get("status")
                    if after != before:
                        moves.append((o, before, after))
            for o in world.new:
                if world.objs[o]["attrs"].get("status") is not None and o not in status_before:
                    moves.append((o, "[*]", world.objs[o]["attrs"]["status"]))
            labels = []
            for o, a, b in moves:
                ok = [t for t in sm["transitions"] if t["src"] == a and t["dst"] == b and
                      (t["event"] == c.event or (c.event.startswith("after") and t["event"].startswith("after")))]
                labels.append(f"{a}→{b}")
                if not ok:
                    add("CO8", stepno, f"{c.name}: the change of state of {o}: {a} → {b} on the event \"{c.event or '—'}\" "
                                       f"is not a transition of the state machine")
            row["state machine"] = ", ".join(labels) or "—"
            if "as" in st:
                env_vars[st["as"]] = env.get("result")
            if dump and dump[0] == name and dump[1] == stepno:
                keep = set(world.new) | {x for (i, a1, b1) in world.links for x in (a1, b1)
                                         if a1 in world.new or b1 in world.new}
                Path(dump[2]).write_text(to_object_puml(world, Path(dump[2]).stem, keep), encoding="utf-8")
            world.pre = None
            world.clock += dt.timedelta(minutes=world.step)
    return {"scenario": name, "title": sc.get("title", ""), "steps": rows,
            "objects": len(world.objs), "links": len(world.links)}


# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", required=True)
    ap.add_argument("--sm", required=True)
    ap.add_argument("--ocl")
    ap.add_argument("--uc", nargs="*", default=[])
    ap.add_argument("--specs")
    ap.add_argument("--contracts", required=True)
    ap.add_argument("--ssd", nargs="*", default=[])
    ap.add_argument("--scenario", nargs="*", default=[])
    ap.add_argument("--json")
    ap.add_argument("--objects", nargs=3, metavar=("SCENARIO", "STEP", "FILE"),
                    help="write the snapshot after a step of a scenario as a PlantUML object diagram")
    a = ap.parse_args()
    dump = (a.objects[0], int(a.objects[1]), a.objects[2]) if a.objects else None

    dom = parse_domain(a.model)
    sm = parse_sm(a.sm)
    roles, contracts, perr = parse_contracts(a.contracts)
    model = Model(dom, roles)
    if a.ocl:
        load_ocl(a.ocl, model)
    findings = [{"rule": "CO0", "file": Path(a.contracts).name, "line": ln, "severity": "error", "message": msg}
                for ln, msg in perr]
    static_contracts(model, sm, contracts, findings, Path(a.contracts).name)
    actors = uc_actors(a.uc)
    specs = parse_specs(a.specs) if a.specs else None
    ssds = {}
    used = set()
    for p in a.ssd:
        d = parse_ssd(p)
        ssds[d["file"]] = d
        used |= check_ssd(d, contracts, actors, specs, findings)
    for c in contracts:
        if a.ssd and c.name not in used:
            findings.append({"rule": "SQ4", "file": Path(a.contracts).name, "line": c.line,
                             "severity": "warning",
                             "message": f"contract \"{c.name}\" matches no message of any SSD"})
    runs = [run_scenario(p, model, sm, contracts, ssds, findings, Path(p).parent, dump) for p in a.scenario]

    out = sys.stdout
    print(f"Model: {Path(a.model).name} ({len(dom['classes'])} classes, {len(dom['assocs'])} associations, "
          f"{len(model.roles)} roles); state machine: {Path(a.sm).name} ({len(sm['transitions'])} transitions); "
          f"OCL invariants: {len(model.invs)}, derived: {len(model.derive)}", file=out)
    print(f"Contracts: {Path(a.contracts).name} — {len(contracts)} operations; SSDs: {len(ssds)}; "
          f"scenarios: {len(runs)}", file=out)
    for r in runs:
        print(f"\nScenario {r['scenario']}: {r['title']}", file=out)
        print("  step | operation | pre | effect | post | invariants | state machine", file=out)
        for row in r["steps"]:
            print(f"  {row['step']:>2} | {row['operation']} | {row['pre']} | {row['effect']} | {row['post']} | "
                  f"{row['invariants']} | {row['state machine']}", file=out)
    print("\nFindings:", file=out)
    order = {"error": 0, "warning": 1}
    for f in sorted(findings, key=lambda f: (f["rule"][:2], int(re.sub(r"\D", "", f["rule"]) or 0),
                                             f["file"], f["line"])):
        print(f"  [{f['rule']}] {f['file']}:{f['line']} {f['severity']}: {f['message']}", file=out)
    errs = sum(1 for f in findings if f["severity"] == "error")
    warns = len(findings) - errs
    by_rule = {}
    for f in findings:
        by_rule[f["rule"]] = by_rule.get(f["rule"], 0) + 1
    print(f"\nSummary: errors {errs}, warnings {warns}; by rule: "
          + (", ".join(f"{k} — {v}" for k, v in sorted(by_rule.items(), key=lambda kv: (kv[0][:2], int(kv[0][2:] or 0))))
             or "none"), file=out)
    if a.json:
        Path(a.json).write_text(json.dumps({"errors": errs, "warnings": warns, "by_rule": by_rule,
                                            "scenarios": runs, "findings": findings,
                                            "operations": len(contracts), "ssd": len(ssds)},
                                           ensure_ascii=False, indent=1), encoding="utf-8")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())

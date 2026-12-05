"""Checking an activity diagram by token semantics and exporting it (section 6.1).

  python tools/activity_check.py <model.act> [--domain domain.puml] [--sm machine.puml] [--var name=literal ...]
                                 [--dot out.puml] [--bpmn out.bpmn] [--bpmn-dot out.puml] [--summary out.json]

Format of a model (.act), one declaration per line, "#" starts a comment:
  activity <Name>; context <Class>
  lane <Name>: id, id, ...
  node <id> <kind> "<label>"
  flow a -> b [guard]
  region R: id, id; interrupted by <event> -> <target>
Node kinds: initial, final, flowFinal, action, object, decision, merge, fork, join, timeEvent, signalEvent.
The label of an object node of the context class is "Class [state]".

Checks:
  AD1 — well-formedness: node references, arity of control nodes, guards of decisions;
  AD2 — several incoming flows of an action or object node (implicit join);
  AD3 — several outgoing flows of an action (implicit fork, information);
  AD4 — deadlocks;
  AD5 — unreachable nodes;
  AD6 — the activity terminates while parallel branches are unfinished (tokens destroyed);
  AD7 — tokens accumulate: more than one token on a flow (missing synchronisation);
  AD8 — the activity cannot be completed from a reachable state;
  AD9 — guards of decisions: unknown identifiers or enumeration literals not covered and no else;
  AD10 — the sequence of states of the context object does not follow the transitions of the state machine.
"""
import json
import re
import sys
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from model_evolution import parse_domain, parse_sm  # noqa: E402

CTRL = {"initial", "final", "flowFinal", "decision", "merge", "fork", "join"}
LIMIT, BOUND = 20000, 3


def parse(path):
    m = {"name": "", "context": "", "nodes": {}, "order": [], "edges": [], "parts": {}, "regions": {}}
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("activity "):
            g = re.match(r"activity\s+(\S+)\s*;\s*context\s+(\S+)", line)
            m["name"], m["context"] = g.group(1), g.group(2)
        elif line.startswith("lane "):
            name, ids = line[len("lane"):].split(":", 1)
            for i in (x.strip() for x in ids.split(",") if x.strip()):
                m["parts"][i] = name.strip()
        elif line.startswith("node "):
            g = re.match(r'node\s+(\S+)\s+(\S+)(?:\s+"([^"]*)")?', line)
            m["nodes"][g.group(1)] = {"kind": g.group(2), "label": g.group(3) or ""}
            m["order"].append(g.group(1))
        elif line.startswith("flow "):
            g = re.match(r"flow\s+(\S+)\s*->\s*(\S+)\s*(?:\[([^\]]*)\])?", line)
            m["edges"].append({"src": g.group(1), "dst": g.group(2), "guard": (g.group(3) or "").strip(),
                               "interrupt": False})
        elif line.startswith("region "):
            g = re.match(r"region\s+(\S+)\s*:\s*([^;]+);\s*interrupted by\s+(\S+)\s*->\s*(\S+)", line)
            ids = [x.strip() for x in g.group(2).split(",") if x.strip()]
            m["regions"][g.group(1)] = {"nodes": set(ids), "event": g.group(3), "target": g.group(4)}
            m["edges"].append({"src": g.group(3), "dst": g.group(4), "guard": "", "interrupt": True,
                               "region": g.group(1)})
    return m


def label(m, n):
    v = m["nodes"][n]
    return f'"{v["label"]}"' if v["label"] else n


class Net:
    def __init__(self, m, env):
        self.m, self.env = m, env
        self.E = m["edges"]
        self.inc = {n: [i for i, e in enumerate(self.E) if e["dst"] == n] for n in m["nodes"]}
        self.out = {n: [i for i, e in enumerate(self.E) if e["src"] == n] for n in m["nodes"]}
        self.region_of_event = {r["event"]: k for k, r in m["regions"].items()}

    def guard_ok(self, e, others):
        g = e["guard"]
        if not g:
            return True
        if g == "else":
            if not self.env:
                return True
            return not any(self.eval(self.E[o]["guard"]) for o in others if self.E[o]["guard"] != "else")
        r = self.eval(g)
        return True if r is None else r

    def eval(self, g):
        x = re.fullmatch(r"\s*(\S+)\s*(=|<>)\s*(\S+)\s*", g)
        if not x or x.group(1) not in self.env:
            return None
        return (self.env[x.group(1)] == x.group(3)) == (x.group(2) == "=")

    def region_active(self, mk, r):
        nodes = self.m["regions"][r]["nodes"]
        return any(mk[i] and (self.E[i]["dst"] in nodes) for i in range(len(self.E)))

    def successors(self, mk):
        res = []
        for n, v in self.m["nodes"].items():
            k, ins, outs = v["kind"], self.inc[n], [i for i in self.out[n] if not self.E[i]["interrupt"]]
            if k in ("timeEvent", "signalEvent") and not ins:
                r = self.region_of_event.get(n)
                if r and self.region_active(mk, r):
                    new = list(mk)
                    for i in range(len(self.E)):
                        if self.E[i]["dst"] in self.m["regions"][r]["nodes"]:
                            new[i] = 0
                    for i in self.out[n]:
                        new[i] += 1
                    res.append((n, tuple(new), False, 0))
                continue
            if k == "initial":
                continue
            if k in ("merge",):
                for i in ins:
                    if mk[i]:
                        new = list(mk)
                        new[i] -= 1
                        for o in outs:
                            new[o] += 1
                        res.append((n, tuple(new), False, 0))
                continue
            if not ins or not all(mk[i] for i in ins):
                continue
            if k == "decision" and len(ins) == 1:
                for o in outs:
                    if self.guard_ok(self.E[o], outs):
                        new = list(mk)
                        new[ins[0]] -= 1
                        new[o] += 1
                        res.append((n, tuple(new), False, 0))
                continue
            new = list(mk)
            for i in ins:
                new[i] -= 1
            if k == "final":
                res.append((n, tuple(0 for _ in mk), True, sum(new)))
                continue
            if k == "join":
                outs = outs[:1]
            for o in outs:
                new[o] += 1
            res.append((n, tuple(new), False, 0))
        return res


def explore(m, env):
    net = Net(m, env)
    start = [0] * len(m["edges"])
    for n, v in m["nodes"].items():
        if v["kind"] == "initial":
            for o in net.out[n]:
                start[o] += 1
    start = tuple(start)
    seen, q, graph = {start: None}, deque([start]), {}
    fired, deadlocks, killed, over, terminal = set(), [], [], [], set()
    while q and len(seen) < LIMIT:
        mk = q.popleft()
        if mk == "END":
            continue
        succ = net.successors(mk)
        graph[mk] = []
        if not succ and any(mk):
            deadlocks.append(mk)
        for n, nm, term, rest in succ:
            fired.add(n)
            if term:
                graph[mk].append("END")
                terminal.add(mk)
                if rest:
                    killed.append((mk, n, rest))
                continue
            graph[mk].append(nm)
            if any(c > 1 for c in nm):
                over.append(nm)
            if any(c > BOUND for c in nm):
                continue
            if nm not in seen:
                seen[nm] = mk
                q.append(nm)
    # can the activity complete: backward reachability from "END"
    rev = {}
    for a, bs in graph.items():
        for b in bs:
            rev.setdefault(b, set()).add(a)
    can, q2 = {"END"}, deque(["END"])
    while q2:
        x = q2.popleft()
        for p in rev.get(x, ()):
            if p not in can:
                can.add(p)
                q2.append(p)
    stuck = [mk for mk in graph if mk not in can and any(mk)]
    return net, len(seen), fired, deadlocks, killed, over, stuck


def obj_state(m, n):
    v = m["nodes"][n]
    if v["kind"] != "object":
        return None
    g = re.match(r"\s*(\S+)\s*\[([^\]]+)\]", v["label"])
    if g and g.group(1) == m["context"]:
        return g.group(2).strip()
    return None


def state_pairs(m):
    """Pairs of consecutive states of the context object along the flows (interruptions included)."""
    succ = {n: [] for n in m["nodes"]}
    for e in m["edges"]:
        succ[e["src"]].append(e["dst"])
    for r in m["regions"].values():
        for n in r["nodes"]:
            succ[n].append(r["event"])
    pred = {n: [] for n in m["nodes"]}
    for e in m["edges"]:
        pred[e["dst"]].append(e["src"])

    def carries_obj(start):
        """Is there an object of the context class on the branch before the join (back to the fork)?"""
        q, seen = deque([start]), set()
        while q:
            x = q.popleft()
            if x in seen:
                continue
            seen.add(x)
            if obj_state(m, x):
                return True
            if m["nodes"][x]["kind"] == "fork":
                continue
            q.extend(pred[x])
        return False

    pairs = set()
    for n in m["nodes"]:
        s0 = obj_state(m, n)
        if not s0:
            continue
        q, seen = deque((n, x) for x in succ[n]), set()
        while q:
            prev, x = q.popleft()
            if x in seen:
                continue
            seen.add(x)
            s1 = obj_state(m, x)
            if s1:
                pairs.add((s0, s1, n, x))
                continue
            if m["nodes"][x]["kind"] == "join" and                     any(carries_obj(p) for p in pred[x] if p != prev) and not carries_obj(prev):
                continue  # the state after the join is set by the other branch
            q.extend((x, y) for y in succ[x])
    return pairs


def describe(m, net, mk):
    return ", ".join(f"{label(m, net.E[i]['src'])}→{label(m, net.E[i]['dst'])}" + (f" ×{c}" if c > 1 else "")
                     for i, c in enumerate(mk) if c)


def check(m, a):
    issues = []

    def bad(code, msg):
        issues.append((code, msg))

    N, E = m["nodes"], m["edges"]
    for e in E:
        for x in (e["src"], e["dst"]):
            if x not in N:
                bad("AD1", f"flow {e['src']}->{e['dst']}: there is no node {x}")
    inc = {n: [e for e in E if e["dst"] == n] for n in N}
    out = {n: [e for e in E if e["src"] == n and not e["interrupt"]] for n in N}
    if not any(v["kind"] == "initial" for v in N.values()):
        bad("AD1", "there is no initial node")
    rules = {"initial": (0, 0, 1, 99), "final": (1, 99, 0, 0), "flowFinal": (1, 99, 0, 0),
             "decision": (1, 1, 2, 99), "merge": (2, 99, 1, 1), "fork": (1, 1, 2, 99),
             "join": (2, 99, 1, 1)}
    for n, v in N.items():
        if v["kind"] in rules:
            a1, a2, b1, b2 = rules[v["kind"]]
            if not (a1 <= len(inc[n]) <= a2 and b1 <= len(out[n]) <= b2):
                bad("AD1", f"{v['kind']} {label(m, n)}: incoming {len(inc[n])}, outgoing {len(out[n])}")
        if v["kind"] == "decision":
            gs = [e["guard"] for e in out[n]]
            if not all(gs):
                bad("AD1", f"decision {label(m, n)}: a flow without a guard")
            if gs.count("else") > 1:
                bad("AD1", f"decision {label(m, n)}: several else")
        if v["kind"] in ("action", "object") and len(inc[n]) > 1:
            bad("AD2", f"{label(m, n)}: incoming flows {len(inc[n])} — implicit join, the action will wait for all of them")
        if v["kind"] == "action" and len(out[n]) > 1:
            bad("AD3", f"{label(m, n)}: outgoing flows {len(out[n])} — implicit fork (information)")
    env = {}
    for x in a.get("--var", []):
        k, _, v = x.partition("=")
        env[k] = v
    net, nstates, fired, deadlocks, killed, over, stuck = explore(m, env)
    for mk in deadlocks[:3]:
        bad("AD4", f"deadlock; tokens: {describe(m, net, mk)}")
    act = {n for n, v in N.items() if v["kind"] not in ("initial",)}
    reach = set(fired)
    for e in E:
        if e["src"] in reach or N.get(e["src"], {}).get("kind") == "initial":
            pass
    for n in sorted(act - fired, key=m["order"].index):
        if N[n]["kind"] in ("final",) and n in fired:
            continue
        bad("AD5", f"{label(m, n)}: the node never fires")
    if killed:
        mk, n, rest = killed[0]
        bad("AD6", f"{label(m, n)} terminates the activity, destroying {rest} token(s) of unfinished branches "
                   f"(states with such a situation: {len(killed)}); example: {describe(m, net, mk)}")
    if over:
        mk = over[0]
        bad("AD7", f"several tokens on a flow (missing synchronisation): {describe(m, net, mk)}")
    if stuck and not deadlocks:
        bad("AD8", f"the activity cannot be completed from {len(stuck)} reachable states")
    dom = parse_domain(a["--domain"]) if a.get("--domain") else None
    if dom:
        attrs = dom["classes"].get(m["context"], {})
        for n, v in N.items():
            if v["kind"] != "decision":
                continue
            gs = [e["guard"] for e in out[n]]
            var, lits = None, set()
            for g in gs:
                x = re.fullmatch(r"\s*(\S+)\s*(=|<>)\s*(\S+)\s*", g)
                if x:
                    if x.group(1) not in attrs:
                        bad("AD9", f"decision {label(m, n)}: \"{x.group(1)}\" is not an attribute of {m['context']}")
                        continue
                    var = x.group(1)
                    enum_t = dom["enums"].get(attrs[var]["type"])
                    if enum_t is not None and x.group(3) not in enum_t:
                        bad("AD9", f"decision {label(m, n)}: \"{x.group(3)}\" is not a literal of the enumeration "
                                   f"{attrs[var]['type']}")
                    if x.group(2) == "=":
                        lits.add(x.group(3))
            if var and "else" not in gs and not any("<>" in g for g in gs):
                enum = dom["enums"].get(attrs[var]["type"], [])
                miss = [l for l in enum if l not in lits]
                if miss:
                    bad("AD9", f"decision {label(m, n)}: the guards do not cover {var} = {', '.join(miss)}; "
                               f"no else — the token will get stuck")
    pairs = state_pairs(m)
    covered = set()
    if a.get("--sm"):
        sm = parse_sm(a["--sm"])
        trans = {(t["src"], t["dst"]) for t in sm["transitions"]}
        for s0, s1, n0, n1 in sorted(pairs):
            if s0 == s1:
                continue
            if (s0, s1) not in trans:
                bad("AD10", f"{m['context']} [{s0}] → [{s1}]: no such transition in the state machine "
                            f"({label(m, n0)} → {label(m, n1)})")
            else:
                covered.add((s0, s1))
    print(f"Activity: {m['name']} (context {m['context']}); nodes {len(N)}, flows {len(E)}, "
          f"lanes {len(set(m['parts'].values()))}, interruptible regions {len(m['regions'])}"
          + (f"; variables: {', '.join(f'{k}={v}' for k, v in env.items())}" if env else ""))
    print(f"Token game: reachable states {nstates}")
    stats = {}
    for code in [f"AD{k}" for k in range(1, 11)]:
        rs = [x for c, x in issues if c == code]
        stats[code] = len(rs)
        info = code == "AD3" or (code == "AD5" and env)  # with fixed variables some branches are unreachable
        mark = "info" if info and rs else ("yes" if not rs else "NO ")
        print(f"[{mark}] {code}: findings {len(rs)}")
        for x in rs:
            print(f"      {x}")
    if a.get("--sm"):
        unc = sorted(trans - covered - {t for t in trans if "[*]" in t})
        print(f"[info] state machine transitions covered by the activity: {len(covered)} of {len(trans - {t for t in trans if '[*]' in t})}"
              + (f"; not covered: {', '.join(f'{x}→{y}' for x, y in unc)}" if unc else ""))
    total = sum(v for k, v in stats.items() if k != "AD3" and not (k == "AD5" and env))
    print(f"Summary: findings {total}")
    if a.get("--summary"):
        Path(a["--summary"]).write_text(json.dumps({"states": nstates, "defects": stats}, ensure_ascii=False),
                                        encoding="utf-8")


# --- export ---
def q(s):
    return '"' + s.replace('"', "'") + '"'


def to_dot(m):
    L = ["@startdot", "digraph G {", "  rankdir=TB; nodesep=0.35; ranksep=0.32; compound=true;",
         '  node [fontname="Arial", fontsize=11]; edge [fontname="Arial", fontsize=10, arrowsize=0.7];']
    region_nodes = {n: r for r, v in m["regions"].items() for n in v["nodes"]}

    def node(n):
        v, k = m["nodes"][n], m["nodes"][n]["kind"]
        st = ""
        if k == "action":
            st = f'shape=box, style="rounded{",dashed" if n in region_nodes else ""}", label={q(v["label"])}'
        elif k == "object":
            st = f"shape=box, label={q(v['label'])}"
        elif k in ("decision", "merge"):
            st = 'shape=diamond, label="", width=0.3, height=0.3'
        elif k in ("fork", "join"):
            st = 'shape=box, style=filled, fillcolor=black, label="", width=1.6, height=0.06'
        elif k == "initial":
            st = 'shape=circle, style=filled, fillcolor=black, label="", width=0.22'
        elif k == "final":
            st = 'shape=doublecircle, style=filled, fillcolor=black, label="", width=0.16'
        elif k == "flowFinal":
            st = 'shape=circle, label="×", width=0.22, fixedsize=true'
        elif k == "timeEvent":
            st = f'shape=invtriangle, label={q("time: " + v["label"])}, fontsize=10'
        elif k == "signalEvent":
            st = f'shape=cds, label={q(v["label"])}, fontsize=10'
        return f"    {q(n)} [{st}];"
    parts = {}
    for n in m["order"]:
        parts.setdefault(m["parts"].get(n, ""), []).append(n)
    for k, (p, ns) in enumerate(parts.items()):
        if p:
            L.append(f'  subgraph cluster_{k} {{ label={q(p)}; style="rounded"; color="gray40"; fontname="Arial";'
                     f' fontsize=12;')
        for n in ns:
            L.append(node(n))
        if p:
            L.append("  }")
    for e in m["edges"]:
        attrs = []
        if e["guard"]:
            attrs.append(f"label={q('[' + e['guard'] + ']')}")
        if e["interrupt"]:
            attrs.append('style=bold, label="interrupts"')
        L.append(f"  {q(e['src'])} -> {q(e['dst'])}" + (f" [{', '.join(attrs)}]" if attrs else "") + ";")
    L += ["}", "@enddot"]
    return "\n".join(L)


def bpmn_view(m):
    """Mapping of the activity to BPMN 2.0: nodes, sequence flows, subprocesses, boundary events, data."""
    kind = {"initial": "startEvent", "final": "endEvent:terminate", "flowFinal": "endEvent",
            "action": "task", "decision": "exclusiveGateway", "merge": "exclusiveGateway",
            "fork": "parallelGateway", "join": "parallelGateway"}
    flow, data = {}, {}
    for n, v in m["nodes"].items():
        if v["kind"] == "object":
            data[n] = v["label"]
        elif v["kind"] in kind:
            flow[n] = kind[v["kind"]]
    boundary = {r["event"]: (rid, m["nodes"][r["event"]]["kind"]) for rid, r in m["regions"].items()}
    # sequence flows: object nodes are "transparent"
    seq, assoc = [], []
    succ = {n: [] for n in m["nodes"]}
    for e in m["edges"]:
        succ[e["src"]].append(e)
    for n in list(flow) + list(boundary):
        for e in succ[n]:
            dst, g = e["dst"], e["guard"]
            while dst in data:
                assoc.append((n, dst))
                nx = succ[dst]
                if not nx:
                    break
                dst = nx[0]["dst"]
            seq.append((n, dst, g))
    return flow, data, boundary, seq, assoc


def to_bpmn(m):
    flow, data, boundary, seq, assoc = bpmn_view(m)
    X = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<definitions xmlns="http://www.omg.org/spec/BPMN/20100524/MODEL" id="defs" '
         'targetNamespace="http://example.org/lambert/delivery">',
         f'  <process id="{m["name"]}" isExecutable="false">']
    lanes = {}
    for n, p in m["parts"].items():
        lanes.setdefault(p, []).append(n)
    X.append('    <laneSet id="ls">')
    for k, (p, ns) in enumerate(lanes.items()):
        X.append(f'      <lane id="lane{k}" name="{p}">' + "".join(f"<flowNodeRef>{n}</flowNodeRef>" for n in ns
                                                              if n in flow) + "</lane>")
    X.append("    </laneSet>")
    in_region = {n: r for r, v in m["regions"].items() for n in v["nodes"]}

    def el(n, ind):
        t, lab = flow[n], m["nodes"][n]["label"]
        nm = f' name="{lab}"' if lab else ""
        if t == "endEvent:terminate":
            return f'{ind}<endEvent id="{n}"{nm}><terminateEventDefinition/></endEvent>'
        return f'{ind}<{t} id="{n}"{nm}/>'
    for n in flow:
        if n not in in_region:
            X.append(el(n, "    "))
    for rid, r in m["regions"].items():
        X.append(f'    <subProcess id="{rid}" name="Region {rid}">')
        for n in r["nodes"]:
            if n in flow:
                X.append(el(n, "      "))
        X.append("    </subProcess>")
        ev, k = r["event"], m["nodes"][r["event"]]["kind"]
        d = (f'<timerEventDefinition><timeDuration>{m["nodes"][ev]["label"]}</timeDuration></timerEventDefinition>'
             if k == "timeEvent" else f'<messageEventDefinition messageRef="{m["nodes"][ev]["label"]}"/>')
        X.append(f'    <boundaryEvent id="{ev}" attachedToRef="{rid}" cancelActivity="true">{d}</boundaryEvent>')
    for n, lab in data.items():
        g = re.match(r"\s*(\S+)\s*\[([^\]]+)\]", lab)
        st = f'<dataState name="{g.group(2)}"/>' if g else ""
        X.append(f'    <dataObjectReference id="{n}" name="{lab}" dataObjectRef="do_{g.group(1) if g else n}">'
                 f"{st}</dataObjectReference>")
    for k, (s, d, g) in enumerate(seq):
        cond = (f'><conditionExpression>{g}</conditionExpression></sequenceFlow>' if g and g != "else" else "/>")
        X.append(f'    <sequenceFlow id="f{k}" sourceRef="{s}" targetRef="{d}"' + cond)
    X += ["  </process>", "</definitions>"]
    return "\n".join(X)


def to_bpmn_dot(m):
    flow, data, boundary, seq, assoc = bpmn_view(m)
    L = ["@startdot", "digraph B {", "  rankdir=TB; nodesep=0.35; ranksep=0.3; compound=true;",
         '  node [fontname="Arial", fontsize=11]; edge [fontname="Arial", fontsize=10, arrowsize=0.7];']
    shape = {"startEvent": 'shape=circle, label="", width=0.3',
             "endEvent": 'shape=circle, penwidth=3, label="", width=0.3',
             "endEvent:terminate": 'shape=doublecircle, style=filled, fillcolor=black, penwidth=3, label="", width=0.2',
             "exclusiveGateway": 'shape=diamond, label="X", width=0.4, height=0.4',
             "parallelGateway": 'shape=diamond, label="+", width=0.4, height=0.4'}
    in_region = {n: r for r, v in m["regions"].items() for n in v["nodes"]}

    def nd(n):
        t = flow[n]
        if t == "task":
            return f'    {q(n)} [shape=box, style=rounded, label={q(m["nodes"][n]["label"])}];'
        return f"    {q(n)} [{shape[t]}];"
    lanes = {}
    for n in m["order"]:
        if n in flow or n in boundary:
            lanes.setdefault(m["parts"].get(n, ""), []).append(n)
    for k, (p, ns) in enumerate(lanes.items()):
        L.append(f'  subgraph cluster_l{k} {{ label={q(p)}; style=solid; color="gray50"; fontname="Arial"; '
                 f'fontsize=12;')
        regs = {}
        for n in ns:
            if n in in_region:
                regs.setdefault(in_region[n], []).append(n)
            elif n in boundary:
                ev = m["nodes"][n]
                L.append(f'    {q(n)} [shape=doublecircle, label={q(("time: " if ev["kind"] == "timeEvent" else "message: ") + ev["label"])}, fontsize=9, width=0.5];')
            else:
                L.append(nd(n))
        for r, rn in regs.items():
            L.append(f'    subgraph cluster_r{r}_{k} {{ label={q("subprocess " + r)}; style="rounded,dashed"; '
                     f'fontsize=10;')
            for n in rn:
                L.append("  " + nd(n))
            L.append("    }")
        L.append("  }")
    for n, lab in data.items():
        L.append(f'  {q(n)} [shape=note, label={q(lab)}, fontsize=10];')
    for s, d, g in seq:
        attrs = f' [label={q(g if g == "else" else "[" + g + "]")}]' if g else ""
        L.append(f"  {q(s)} -> {q(d)}{attrs};")
    for rid, r in m["regions"].items():
        first = sorted(r["nodes"], key=m["order"].index)[0]
        L.append(f'  {q(r["event"])} -> {q(first)} [style=dotted, arrowhead=none, label="boundary event"];')
    for s, o in assoc:
        L.append(f'  {q(s)} -> {q(o)} [style=dotted, arrowhead=open];')
    L += ["}", "@enddot"]
    return "\n".join(L)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    a = {"--var": []}
    pos = []
    i = 0
    while i < len(args):
        if args[i] == "--var":
            a["--var"].append(args[i + 1])
            i += 2
        elif args[i].startswith("--"):
            a[args[i]] = args[i + 1]
            i += 2
        else:
            pos.append(args[i])
            i += 1
    m = parse(pos[0])
    check(m, a)
    if a.get("--dot"):
        Path(a["--dot"]).write_text(to_dot(m), encoding="utf-8")
    if a.get("--bpmn"):
        Path(a["--bpmn"]).write_text(to_bpmn(m), encoding="utf-8")
    if a.get("--bpmn-dot"):
        Path(a["--bpmn-dot"]).write_text(to_bpmn_dot(m), encoding="utf-8")


if __name__ == "__main__":
    main()

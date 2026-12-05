"""Hierarchical UML state machines: static check and execution by the PSSM semantics (section 6.3).

Supported (a subset of PlantUML): composite states `state X { … }`, orthogonal regions (`--` or `||`),
initial and final pseudostates `[*]` in every region, shallow history `X[H]`, entry/exit/do/defer,
transitions `A --> B : event [guard] / action; action`, completion transitions (without a trigger), time events
`after(N min)`.

Execution semantics (simplified PSSM):
  * a FIFO event pool; one "run-to-completion" step processes one event;
  * completion events have priority over the events of the pool;
  * for every active leaf state the deepest state on the path to the root is sought that has an enabled
    transition on the event or defers it (the inner one overrides the outer one);
  * a maximal set of non-conflicting transitions fires (one per orthogonal region);
  * several enabled transitions of one state are non-determinism (the first is chosen and recorded);
  * a deferred event returns to the pool after the configuration changes;
  * order of a step: exit (inner to outer) → actions of the transition → entry (outer to inner).

  python tools/hsm.py check  <machine.puml> [--contracts c.ct] [--statuses Enumeration --model domain.puml] [--json f]
  python tools/hsm.py run    <machine.puml> <scenario.json> [--trace]
  python tools/hsm.py diff   <machine_A.puml> <machine_B.puml> <scenario.json> …
"""
import argparse
import heapq
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ocl_mini import Evaluator, OclError, parse as ocl_parse  # noqa: E402

W = r"[^\W\d][\wʼ]*"
DO_DURATION = {"cooking": 20}              # duration of a doActivity, min (as in sm_exec.py, section 3.3)
TRANS = re.compile(r"^\s*(\[\*\]|" + W + r"(?:\[H\*?\])?)\s+-+(?:\[[^\]]*\])?-*>\s+(\[\*\]|" + W + r"(?:\[H\*?\])?)\s*(?::\s*(.*))?$")
BEHAV = re.compile(r"^\s*(?:state\s+)?(" + W + r")\s*:\s*(entry|exit|do|defer)\s*/\s*(.+)$")
OPEN = re.compile(r"^\s*state\s+(?:\"[^\"]*\"\s+as\s+)?(" + W + r")(?:\s*<<\s*(\w+)\s*>>)?\s*\{\s*$")
DECL = re.compile(r"^\s*state\s+(?:\"[^\"]*\"\s+as\s+)?(" + W + r")(?:\s*<<\s*(\w+)\s*>>)?\s*$")


class St:
    def __init__(self, name, region, line):
        self.name, self.region, self.line = name, region, line
        self.regions = []
        self.entry, self.exit, self.do = [], [], None
        self.defer = set()
        self.kind = "state"      # state | final | choice
        self.implicit = False

    @property
    def composite(self):
        return bool(self.regions)


class Rg:
    def __init__(self, name, owner):
        self.name, self.owner = name, owner
        self.states = []
        self.initial = None       # (target, effects, line)


class Tr:
    def __init__(self, src, dst, event, guard, effects, line, region):
        self.src, self.dst, self.event, self.guard, self.effects, self.line = src, dst, event, guard, effects, line
        self.region = region      # the region in which the transition is written (for [*])
        self.ast = None
        if guard:
            try:
                self.ast = ocl_parse(guard.replace("∧", " and ").replace("≠", "<>"))
            except OclError:
                self.ast = None

    def label(self):
        s = self.event or "(completion)"
        if self.guard:
            s += f" [{self.guard}]"
        if self.effects:
            s += " / " + "; ".join(self.effects)
        return s


class Machine:
    def __init__(self, path):
        self.path = Path(path)
        self.states = {}
        self.trans = []
        self.top = Rg("top", None)
        self.regions = [self.top]
        self.errors = []
        self._parse()

    # ---------------------------------------------------------------- parsing
    def _state(self, name, region, line, implicit=False):
        if name not in self.states:
            s = St(name, region, line)
            s.implicit = implicit
            self.states[name] = s
            region.states.append(s)
        else:
            s = self.states[name]
            if s.implicit and not implicit and s.region is not region:
                s.region.states.remove(s)      # declared later inside a composite state
                s.region = region
                region.states.append(s)
                s.line = line
            if not implicit:
                s.implicit = False
        return self.states[name]

    def _parse(self):
        stack = [self.top]
        finals = {}
        for no, raw in enumerate(self.path.read_text(encoding="utf-8").splitlines(), 1):
            line = raw.split("'")[0] if raw.strip().startswith("'") else raw
            s = line.strip()
            if not s or s.startswith("@") or s.startswith("skinparam") or s.startswith("hide") or s.startswith("note"):
                continue
            m = OPEN.match(s)
            if m:
                st = self._state(m.group(1), stack[-1], no)
                rg = Rg(f"{st.name}.1", st)
                st.regions.append(rg)
                self.regions.append(rg)
                stack.append(rg)
                continue
            if s == "}" and len(stack) > 1:
                stack.pop()
                continue
            if s in ("--", "||") and len(stack) > 1:
                owner = stack[-1].owner
                rg = Rg(f"{owner.name}.{len(owner.regions) + 1}", owner)
                owner.regions.append(rg)
                self.regions.append(rg)
                stack[-1] = rg
                continue
            m = DECL.match(s)
            if m:
                st = self._state(m.group(1), stack[-1], no)
                if m.group(2) == "choice":
                    st.kind = "choice"
                continue
            b = BEHAV.match(s)
            if b and "-->" not in s:
                st = self._state(b.group(1), stack[-1], no)
                kind, val = b.group(2), b.group(3).strip()
                if kind == "entry":
                    st.entry += [x.strip() for x in val.split(";")]
                elif kind == "exit":
                    st.exit += [x.strip() for x in val.split(";")]
                elif kind == "do":
                    st.do = val
                else:
                    st.defer |= {x.strip() for x in val.split(",")}
                continue
            t = TRANS.match(s)
            if t:
                src, dst, lab = t.group(1), t.group(2), (t.group(3) or "").strip()
                ev = re.match(r"([^\[/]*)", lab).group(1).strip()
                guard = (re.search(r"\[([^\]]*)\]", lab) or [None, ""])[1].strip()
                effs = [x.strip() for x in lab.split("/", 1)[1].split(";")] if "/" in lab else []
                rg = stack[-1]
                if src == "[*]":
                    tgt = self._state(dst, rg, no, implicit=rg is self.top) if "[H" not in dst else None
                    rg.initial = (dst, effs, no, ev)
                    continue
                if dst == "[*]":
                    key = rg.name
                    if key not in finals:
                        fs = St(f"⊙{rg.owner.name if rg.owner else 'top'}{len(finals) + 1}", rg, no)
                        fs.kind = "final"
                        self.states[fs.name] = fs
                        rg.states.append(fs)
                        finals[key] = fs.name
                    dst = finals[key]
                for x in (src, dst):
                    base = x.split("[")[0]
                    if base not in self.states:
                        self._state(base, rg, no, implicit=True)
                self.trans.append(Tr(src, dst, ev, guard, effs, no, rg))
                continue
            self.errors.append((no, f"unrecognised line: \"{s}\""))

    # ---------------------------------------------------------------- structure
    def parent(self, name):
        rg = self.states[name].region
        return rg.owner.name if rg.owner else None

    def ancestors(self, name):
        out = []
        p = self.parent(name)
        while p:
            out.append(p)
            p = self.parent(p)
        return out

    def is_desc(self, a, b):
        """a is a descendant of b (or b)."""
        return a == b or b in self.ancestors(a)

    def leaves(self):
        return [s for s in self.states.values() if not s.composite and s.kind != "choice"]


# ============================================================================== execution
class Run:
    def __init__(self, m, context=None, trace=False):
        self.m = m
        self.ctx = dict(context or {})
        self.active = set()
        self.region_done = set()
        self.pool = []          # (time, order, event)
        self.deferred = []
        self.completion = []
        self.timers = []        # (time, order, state, transition)
        self.now = 0
        self.seq = 0
        self.log = []
        self.actions = []
        self.events_log = []
        self.nondet = []
        self.trace = trace
        self.started = False
        self.history = {}

    # --- interface for OCL
    def nav(self, ref, name, pre):
        raise OclError("navigation is not supported in guards of a state machine")

    def all_instances(self, cls, pre=False):
        raise OclError("allInstances is not supported")

    def is_new(self, r):
        return False

    def enum_ok(self, e, lit):
        return True

    def fn(self, name, args):
        if name in ("oclIsInState",):
            return args[0] in self.active
        raise OclError(f"unknown function {name}()")

    def guard_ok(self, t):
        if not t.guard:
            return True
        if t.ast is None:
            return False
        env = {s: s for s in self.m.states}
        env.update({k: k for k in ("card", "cash", "wallet", "customer", "operator")})
        env.update(self.ctx)
        try:
            return bool(Evaluator(self).ev(t.ast, env))
        except OclError:
            return False

    # --- entry / exit
    def enter(self, name, path_to=None):
        st = self.m.states[name]
        if name in self.active:
            return
        p = self.m.parent(name)
        if p and p not in self.active:
            self.enter(p, path_to)
            return
        self.active.add(name)
        if self.STATUSES is not None and name in self.STATUSES:
            self.last_status = name
        for a in st.entry:
            self.actions.append(f"entry {name}/{a}")
        for t in self.m.trans:
            if t.src == name and t.event.startswith("after"):
                mins = int(re.search(r"\d+", t.event).group())
                self.seq += 1
                heapq.heappush(self.timers, (self.now + mins, self.seq, name, id(t)))
        if st.kind == "final":
            rg = st.region
            self.region_done.add(rg.name)
            if rg.owner and all(r.name in self.region_done for r in rg.owner.regions):
                self.completion.append(rg.owner.name)
            return
        if st.composite:
            for rg in st.regions:
                tgt = None
                if path_to:
                    tgt = next((s.name for s in rg.states if self.m.is_desc(path_to, s.name)), None)
                if tgt:
                    self.enter(tgt, path_to)
                elif rg.initial:
                    dst, effs, _, _ = rg.initial
                    if "[H" in dst:
                        dst = self.history.get(rg.name, None) or dst.split("[")[0]
                    for e in effs:
                        self.actions.append(f"init/{e}")
                    self.enter(dst)
        elif not st.do:
            self.completion.append(name)
        else:
            self.seq += 1
            heapq.heappush(self.timers, (self.now + DO_DURATION.get(st.do, 10), self.seq, name, "do"))

    def exit(self, name):
        if name not in self.active:
            return
        st = self.m.states[name]
        for rg in st.regions:
            for s in rg.states:
                if s.name in self.active:
                    if s.kind != "final":
                        self.history[rg.name] = s.name
                    self.exit(s.name)
            self.region_done.discard(rg.name)
        for a in st.exit:
            self.actions.append(f"exit {name}/{a}")
        if st.do:
            self.actions.append(f"aborted do/{st.do}")
        self.active.discard(name)
        self.timers = [x for x in self.timers if x[2] != name]
        heapq.heapify(self.timers)
        self.completion = [c for c in self.completion if c != name]

    def fire(self, t):
        src = t.src.split("[")[0]
        dst = t.dst.split("[")[0]
        # least common ancestor (an external transition exits both source and target)
        anc_s = [src] + self.m.ancestors(src)
        anc_d = [dst] + self.m.ancestors(dst)
        lca = next((a for a in self.m.ancestors(src) if a in anc_d), None)
        if src == dst:
            lca = self.m.parent(src)
        # exit the child of the LCA on the path to the source
        top_exit = src
        for a in anc_s:
            if self.m.parent(a) == lca:
                top_exit = a
                break
        self.exit(top_exit)
        for e in t.effects:
            self.actions.append(f"{t.event or 'completion'}/{e}")
        if "[H" in t.dst:
            rg = self.m.states[dst].regions[0]
            h = self.history.get(rg.name)
            self.enter(dst)
            if h and h not in self.active:
                # entry by history instead of the initial state
                for s in list(self.active):
                    if s != dst and dst in self.m.ancestors(s):
                        self.exit(s)
                self.enter(h)
        else:
            self.enter(dst, dst)

    # --- RTC step
    def enabled(self, event):
        """Returns (transitions, deferred?) by the rule "the inner overrides the outer"."""
        chosen, deferred = [], False
        for leaf in sorted(s for s in self.active if not self.m.states[s].composite):
            for st in [leaf] + self.m.ancestors(leaf):
                cand = [t for t in self.m.trans if t.src.split("[")[0] == st and t.event == event and self.guard_ok(t)]
                if cand:
                    if len(cand) > 1:
                        self.nondet.append((self.now, event, st, [c.line for c in cand]))
                    if cand[0] not in chosen:
                        chosen.append(cand[0])
                    break
                if event in self.m.states[st].defer:
                    deferred = True
                    break
        # conflicts: transitions with intersecting exit sets — keep the inner one
        final = []
        for t in chosen:
            src = t.src.split("[")[0]
            if any(self.m.is_desc(src, f.src.split("[")[0]) or self.m.is_desc(f.src.split("[")[0], src) for f in final):
                continue
            final.append(t)
        return final, deferred

    def dispatch(self, event, src="pool"):
        before = self.status()
        self.actions = []
        ts, deferred = self.enabled(event)
        if ts:
            for t in ts:
                if t.src.split("[")[0] in self.active:
                    self.fire(t)
            outcome = "; ".join(f"{t.src}→{t.dst.split('[')[0]}" for t in ts)
        elif deferred:
            self.deferred.append(event)
            outcome = "deferred"
        else:
            outcome = "discarded"
        self.events_log.append({"time": self.now, "event": event, "source": src, "before": before,
                                "result": outcome, "after": self.status(), "actions": list(self.actions),
                                "configuration": sorted(self.active)})
        changed = bool(ts)
        # completion events
        guard = 0
        while self.completion and guard < 50:
            guard += 1
            st = self.completion.pop(0)
            if st not in self.active:
                continue
            self.actions = []
            cand = [t for t in self.m.trans if t.src == st and not t.event and self.guard_ok(t)]
            if cand:
                self.fire(cand[0])
                changed = True
                self.events_log.append({"time": self.now, "event": f"completion({st})", "source": "completion",
                                        "before": None, "result": f"{cand[0].src}→{cand[0].dst}",
                                        "after": self.status(), "actions": list(self.actions),
                                        "configuration": sorted(self.active)})
        entry = self.events_log[-1] if src != "completion" else None
        if changed and self.deferred:
            evs, self.deferred = self.deferred, []
            for e in evs:
                self.dispatch(e, "deferred")
        if src == "pool":
            # status after the whole step (with completion events and reprocessed deferred events)
            for e in reversed(self.events_log):
                if e["source"] == "pool":
                    e["after_step"] = self.status()
                    break

    def start(self, event=None):
        rg = self.m.top
        dst, effs, _, ev = rg.initial
        self.actions = [f"init/{e}" for e in effs]
        self.enter(dst, dst)
        self.started = True
        self.events_log.append({"time": self.now, "event": event or "(start)", "source": "pool", "before": "[*]",
                                "result": f"[*]→{dst}", "after": self.status(), "actions": list(self.actions),
                                "configuration": sorted(self.active)})
        while self.completion:
            st = self.completion.pop(0)
            cand = [t for t in self.m.trans if t.src == st and not t.event and self.guard_ok(t)]
            if cand and st in self.active:
                self.fire(cand[0])

    def advance(self, t):
        while self.timers and self.timers[0][0] <= t:
            tm, _, st, tid = heapq.heappop(self.timers)
            self.now = tm
            if tid == "do":
                if st in self.active:
                    self.actions = [f"finished do/{self.m.states[st].do}"]
                    self.completion.append(st)
                    while self.completion:
                        c = self.completion.pop(0)
                        cand = [t for t in self.m.trans if t.src == c and not t.event and self.guard_ok(t)]
                        if cand and c in self.active:
                            self.fire(cand[0])
                    self.events_log.append({"time": tm, "event": f"completion({st})", "source": "time", "before": None,
                                            "result": "do finished", "after": self.status(),
                                            "actions": list(self.actions), "configuration": sorted(self.active)})
                    if self.deferred:
                        evs, self.deferred = self.deferred, []
                        for e in evs:
                            self.dispatch(e, "deferred")
                continue
            tr = next(x for x in self.m.trans if id(x) == tid)
            if st in self.active and self.guard_ok(tr):
                self.actions = []
                self.fire(tr)
                while self.completion:
                    c = self.completion.pop(0)
                    cand = [t for t in self.m.trans if t.src == c and not t.event and self.guard_ok(t)]
                    if cand and c in self.active:
                        self.fire(cand[0])
                self.events_log.append({"time": tm, "event": tr.event, "source": "time", "before": None,
                                        "result": f"{tr.src}→{tr.dst}", "after": self.status(),
                                        "actions": list(self.actions), "configuration": sorted(self.active)})
                if self.deferred:
                    evs, self.deferred = self.deferred, []
                    for e in evs:
                        self.dispatch(e, "deferred")
        self.now = max(self.now, t)

    STATUSES = None

    def status(self):
        st = [s for s in sorted(self.active) if self.STATUSES is None or s in self.STATUSES]
        if self.STATUSES is not None:
            return ",".join(st) if st else ("[*]" if not self.active else getattr(self, "last_status", "[completed]"))
        leaves = [s for s in st if not self.m.states[s].composite]
        return ",".join(leaves)


def run_scenario(m, sc, statuses=None):
    r = Run(m, sc.get("context", {}))
    r.STATUSES = statuses
    init_ev = m.top.initial[3] if m.top.initial else ""
    for tm, ev in sc["events"]:
        r.advance(tm)
        if not r.started:
            if not init_ev or ev == init_ev:
                r.start(ev)
                continue
        r.dispatch(ev)
    r.advance(sc.get("end", sc["events"][-1][0]))
    return r


# ============================================================================== static checks
def guards_exclusive(g1, g2):
    if not g1 or not g2:
        return False
    if g1 == g2:
        return False
    a = re.match(r"\s*(" + W + r")\s*(=|<>)\s*(" + W + r")\s*$", g1)
    b = re.match(r"\s*(" + W + r")\s*(=|<>)\s*(" + W + r")\s*$", g2)
    if a and b and a.group(1) == b.group(1):
        if a.group(2) == "=" and b.group(2) == "=":
            return a.group(3) != b.group(3)
        if {a.group(2), b.group(2)} == {"=", "<>"}:
            return a.group(3) == b.group(3)
    return True   # complex guards are considered exclusive (checked dynamically)


def check(m, contracts=None, statuses=None):
    F = []

    def add(rule, line, msg, sev="error"):
        F.append({"rule": rule, "line": line, "severity": sev, "message": msg})

    for no, msg in m.errors:
        add("SM0", no, msg)
    # SM1 — initial pseudostates of regions
    for rg in m.regions:
        real = [s for s in rg.states if s.kind == "state"]
        if real and not rg.initial:
            entered_directly = all(any(t.dst.split("[")[0] == s.name and m.parent(t.src.split("[")[0]) != (rg.owner.name if rg.owner else None)
                                       for t in m.trans) for s in real)
            if not entered_directly:
                add("SM1", real[0].line, f"region {rg.name}: no initial pseudostate — default entry into the region "
                                         f"is undefined")
    # SM2 — reachability
    reach, frontier = set(), []
    if m.top.initial:
        frontier.append(m.top.initial[0].split("[")[0])
    while frontier:
        s = frontier.pop()
        if s in reach:
            continue
        reach.add(s)
        st = m.states[s]
        for a in m.ancestors(s):
            frontier.append(a)
        for rg in st.regions:
            if rg.initial:
                frontier.append(rg.initial[0].split("[")[0])
        for t in m.trans:
            src = t.src.split("[")[0]
            if src == s or src in m.ancestors(s):
                frontier.append(t.dst.split("[")[0])
        if st.kind == "state" and not st.composite:
            pass
    for s in m.states.values():
        if s.name not in reach and s.kind == "state":
            add("SM2", s.line, f"state \"{s.name}\" is unreachable from the initial state")
    # SM3 — dead-end states
    for s in m.states.values():
        if s.kind != "state" or s.composite:
            continue
        outs = [t for t in m.trans if t.src.split("[")[0] in [s.name] + m.ancestors(s.name)]
        if not outs and s.region.owner is None:
            add("SM3", s.line, f"state \"{s.name}\" has no outgoing transitions and is not final", "warning")
    # SM4 — conflicts (non-determinism)
    by = {}
    for t in m.trans:
        by.setdefault((t.src, t.event), []).append(t)
    for (src, ev), ts in by.items():
        for i in range(len(ts)):
            for j in range(i + 1, len(ts)):
                if not guards_exclusive(ts[i].guard, ts[j].guard):
                    add("SM4", ts[j].line, f"transitions from \"{src}\" on \"{ev or 'completion'}\" (lines {ts[i].line}, "
                                           f"{ts[j].line}) have no mutually exclusive guards — non-determinism")
    # SM6 — deferred events
    for s in m.states.values():
        for e in s.defer:
            handlers = [t for t in m.trans if t.event == e]
            if not handlers:
                add("SM6", s.line, f"state \"{s.name}\" defers \"{e}\", but no transition handles this event")
            own = [t for t in handlers if t.src.split("[")[0] == s.name]
            if own:
                add("SM6", s.line, f"state \"{s.name}\" both defers \"{e}\" and has a transition on it — the deferral "
                                   f"will never apply", "warning")
    # SM7 — doActivity patterns [Elekes et al., 2024]
    for s in m.states.values():
        if s.do:
            if any(t.src == s.name and not t.event for t in m.trans):
                add("SM7", s.line, f"\"{s.name}\": do/{s.do} with a completion transition — the state will not complete until "
                                   f"the activity ends; external events will not speed up the transition", "warning")
            if s.composite:
                add("SM7", s.line, f"\"{s.name}\": do/{s.do} in a composite state runs in parallel with the substates — "
                                   f"races are possible", "warning")
            ev_here = [t.event for t in m.trans if t.src == s.name and t.event]
            if ev_here:
                add("SM7", s.line, f"\"{s.name}\": do/{s.do} is interrupted by events {', '.join(sorted(set(ev_here)))} "
                                   f"— check whether the interruption is acceptable", "warning")
    # SM10 — illegal transitions from final states
    for t in m.trans:
        if m.states[t.src.split("[")[0]].kind == "final":
            add("SM10", t.line, "a transition from a final state")
    # SM5 — the "state × event" matrix
    events = sorted({t.event for t in m.trans if t.event and not t.event.startswith("after")})
    matrix = {}
    for s in m.leaves():
        if s.kind != "state":
            continue
        row = {}
        for e in events:
            chain = [s.name] + m.ancestors(s.name)
            h = (None, "discarded")
            for c in chain:
                if any(t.src.split("[")[0] == c and t.event == e for t in m.trans):
                    h = (c, "transition")
                    break
                if e in m.states[c].defer:
                    h = (c, "deferred")
                    break
            row[e] = h[1] if h[0] is None or h[0] == s.name else f"{h[1]} ({h[0]})"
        matrix[s.name] = row
    # SM8 — consistency with the contracts
    if contracts and statuses:
        for c in contracts:
            if not c.event:
                continue
            pre = " ".join(t for (_, _, t, _) in c.pre)
            allowed = set(re.findall(r"status\s*=\s*" + W + r"::(" + W + r")", pre))
            targets = set()

            def walk(nodes):
                for (_, t, kids) in nodes:
                    mm = re.match(r"set\s+" + W + r"\.status\s*:=\s*" + W + r"::(" + W + r")", t)
                    if mm:
                        targets.add(mm.group(1))
                    walk(kids)
            walk(c.effect)
            if not targets:
                continue
            for s in sorted(allowed):
                if s not in m.states:
                    add("SM8", 0, f"contract {c.name}: state \"{s}\" of the precondition is absent from the state machine")
                    continue
                chain = [s] + m.ancestors(s)
                ts = [t for t in m.trans if t.src.split("[")[0] in chain and t.event == c.event]
                if not ts:
                    if any(c.event in m.states[x].defer for x in chain):
                        add("SM8", 0, f"contract {c.name} allows \"{c.event}\" in state \"{s}\", but the state machine defers it",
                            "warning")
                    else:
                        add("SM8", 0, f"contract {c.name} allows \"{c.event}\" in state \"{s}\", but the state machine discards it")
                    continue
                reach_st = set()
                for t in ts:
                    d = t.dst.split("[")[0]
                    reach_st |= {x for x in m.states if m.is_desc(x, d) and x in statuses} | ({d} & set(statuses))
                    reach_st |= {a for a in m.ancestors(d) if a in statuses}
                if not (reach_st & targets):
                    add("SM8", ts[0].line, f"contract {c.name}: \"{c.event}\" from state \"{s}\" leads to "
                                           f"{', '.join(sorted(reach_st)) or '—'}, but the contract sets "
                                           f"{', '.join(sorted(targets))}")
    return F, matrix, events


# ============================================================================== CLI
def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("sm")
    c.add_argument("--contracts")
    c.add_argument("--model")
    c.add_argument("--statuses", default="OrderStatus")
    c.add_argument("--json")
    r = sub.add_parser("run")
    r.add_argument("sm")
    r.add_argument("scenario")
    r.add_argument("--model")
    r.add_argument("--statuses", default="OrderStatus")
    d = sub.add_parser("diff")
    d.add_argument("a")
    d.add_argument("b")
    d.add_argument("scenarios", nargs="+")
    d.add_argument("--model")
    d.add_argument("--statuses", default="OrderStatus")
    d.add_argument("--json")
    a = ap.parse_args()

    statuses = None
    if getattr(a, "model", None):
        from model_evolution import parse_domain
        statuses = set(parse_domain(a.model)["enums"].get(a.statuses, []))

    if a.cmd == "check":
        m = Machine(a.sm)
        contracts = None
        if a.contracts:
            from ssd_check import parse_contracts
            contracts = parse_contracts(a.contracts)[1]
        F, matrix, events = check(m, contracts, statuses)
        comp = [s for s in m.states.values() if s.composite]
        nreg = sum(len(s.regions) for s in comp)
        print(f"State machine {m.path.name}: states {sum(1 for s in m.states.values() if s.kind == 'state')} "
              f"(composite {len(comp)}, with {nreg} regions), transitions {len(m.trans)}, "
              f"events {len(events)}, deferrals {sum(len(s.defer) for s in m.states.values())}")
        print("\nMatrix \"state × event\" (t — transition, d — deferred, · — discarded; in brackets — the owning state):")
        short = {"transition": "t", "deferred": "d", "discarded": "·"}
        print("  state | " + " | ".join(events))
        handled = 0
        for s, row in matrix.items():
            cells = []
            for e in events:
                v = row[e]
                k = v.split(" ")[0]
                own = v[len(k):].strip(" ()")
                cells.append(short[k] + (f"({own})" if own else ""))
                handled += k != "discarded"
            print(f"  {s} | " + " | ".join(cells))
        total = len(matrix) * len(events)
        print(f"  handled or deferred: {handled} of {total} pairs")
        print("\nFindings:")
        for f in sorted(F, key=lambda f: (int(re.sub(r'\D', '', f['rule']) or 0), f["line"])):
            print(f"  [{f['rule']}] line {f['line']} {f['severity']}: {f['message']}")
        errs = sum(1 for f in F if f["severity"] == "error")
        by = {}
        for f in F:
            by[f["rule"]] = by.get(f["rule"], 0) + 1
        print(f"\nSummary: errors {errs}, warnings {len(F) - errs}; "
              + (", ".join(f"{k} — {v}" for k, v in sorted(by.items(), key=lambda kv: int(kv[0][2:] or 0))) or "no findings"))
        if a.json:
            Path(a.json).write_text(json.dumps({"errors": errs, "warnings": len(F) - errs, "by_rule": by,
                                                "states": sum(1 for s in m.states.values() if s.kind == 'state'),
                                                "transitions": len(m.trans), "matrix": matrix, "findings": F,
                                                "handled_pairs": handled, "total_pairs": total},
                                               ensure_ascii=False, indent=1), encoding="utf-8")
        return 1 if errs else 0

    if a.cmd == "run":
        m = Machine(a.sm)
        sc = json.loads(Path(a.scenario).read_text(encoding="utf-8"))
        rr = run_scenario(m, sc, statuses)
        print(f"Scenario {Path(a.scenario).name}: {sc.get('title', '')}; context {sc.get('context', {})}")
        print("  time | event | source | result | status after | actions")
        for e in rr.events_log:
            print(f"  {e['time']:>3} | {e['event']} | {e['source']} | {e['result']} | {e['after']} | "
                  f"{', '.join(e['actions'])}")
        print(f"  final configuration: {', '.join(sorted(rr.active)) or '—'}; deferred: {rr.deferred or '—'}")
        amb = sorted({e["after"] for e in rr.events_log if "," in str(e["after"])})
        for a_ in amb:
            print(f"  [SM9] ambiguous projection of the configuration onto the status enumeration: {a_}")
        for n in rr.nondet:
            print(f"  NON-DETERMINISM: time {n[0]}, event {n[1]}, state {n[2]}, lines {n[3]}")
        return 0

    if a.cmd == "diff":
        ma, mb = Machine(a.a), Machine(a.b)
        out, ndiff = [], 0
        print(f"Differential execution: A = {ma.path.name}, B = {mb.path.name}")
        for p in a.scenarios:
            sc = json.loads(Path(p).read_text(encoding="utf-8"))
            ra, rb = run_scenario(ma, sc, statuses), run_scenario(mb, sc, statuses)
            la = [(e["event"], e.get("after_step", e["after"])) for e in ra.events_log if e["source"] == "pool"]
            lb = [(e["event"], e.get("after_step", e["after"])) for e in rb.events_log if e["source"] == "pool"]
            sa = [x[1] for x in la]
            sb = [x[1] for x in lb]
            sa.append(ra.status())
            sb.append(rb.status())
            same = sa == sb
            ndiff += not same
            print(f"\n  {Path(p).name}: {sc.get('title', '')} — {'identical' if same else 'DIVERGENCE'}")
            print(f"    A: {' → '.join(dict.fromkeys(sa))}")
            print(f"    B: {' → '.join(dict.fromkeys(sb))}")
            if not same:
                for (ea, xa), (eb, xb) in zip(la, lb):
                    if xa != xb:
                        print(f"    first divergence: event \"{ea}\"/\"{eb}\": A → {xa}, B → {xb}")
                        break
            out.append({"scenario": Path(p).name, "title": sc.get("title", ""), "same": same,
                        "A": sa, "B": sb, "deferred_B": sum(1 for e in rb.events_log if e["result"] == "deferred"),
                        "discarded_A": sum(1 for e in ra.events_log if e["result"] == "discarded"),
                        "discarded_B": sum(1 for e in rb.events_log if e["result"] == "discarded")})
        print(f"\nSummary: scenarios {len(a.scenarios)}, divergences {ndiff}")
        if a.json:
            Path(a.json).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())

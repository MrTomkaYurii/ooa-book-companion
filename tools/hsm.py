"""Ієрархічні автомати станів UML: статична перевірка й виконання за семантикою PSSM (підрозділ 6.3).

Підтримано (підмножина PlantUML): складені стани `state X { … }`, ортогональні регіони (`--` або `||`),
початкові й кінцеві псевдостани `[*]` у кожному регіоні, неглибока історія `X[H]`, entry/exit/do/defer,
переходи `A --> B : подія [умова] / дія; дія`, переходи завершення (без тригера), події часу `after(N хв)`.

Семантика виконання (спрощена PSSM):
  * пул подій FIFO; крок «виконання до завершення» обробляє одну подію;
  * події завершення мають пріоритет над подіями пулу;
  * для кожного активного листового стану шукається найглибший стан на шляху до кореня, який має
    дозволений перехід за подією або відкладає її (внутрішнє перекриває зовнішнє);
  * спрацьовує максимальна множина неконфліктних переходів (по одному на ортогональний регіон);
  * кілька дозволених переходів з одного стану — недетермінованість (обирається перший, фіксується);
  * відкладена подія повертається в пул після зміни конфігурації;
  * порядок кроку: exit (від внутрішніх до зовнішніх) → дії переходу → entry (від зовнішніх до внутрішніх).

  python tools/hsm.py check  <автомат.puml> [--contracts c.ct] [--statuses Перелік --model domain.puml] [--json f]
  python tools/hsm.py run    <автомат.puml> <сценарій.json> [--trace]
  python tools/hsm.py diff   <автомат_A.puml> <автомат_B.puml> <сценарій.json> …
"""
import argparse
import heapq
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ocl_mini_uk import Evaluator, OclError, parse as ocl_parse  # noqa: E402

W = r"[^\W\d][\wʼ]*"
DO_DURATION = {"приготування": 20}          # тривалість doActivity, хв (як у sm_exec.py, підрозділ 3.3)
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
        self.region = region      # регіон, у якому записано перехід (для [*])
        self.ast = None
        if guard:
            try:
                self.ast = ocl_parse(guard.replace("∧", " and ").replace("≠", "<>"))
            except OclError:
                self.ast = None

    def label(self):
        s = self.event or "(завершення)"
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

    # ---------------------------------------------------------------- розбір
    def _state(self, name, region, line, implicit=False):
        if name not in self.states:
            s = St(name, region, line)
            s.implicit = implicit
            self.states[name] = s
            region.states.append(s)
        else:
            s = self.states[name]
            if s.implicit and not implicit and s.region is not region:
                s.region.states.remove(s)      # оголошено пізніше всередині складеного стану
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
            self.errors.append((no, f"нерозпізнаний рядок: «{s}»"))

    # ---------------------------------------------------------------- структура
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
        """a є нащадком b (або b)."""
        return a == b or b in self.ancestors(a)

    def leaves(self):
        return [s for s in self.states.values() if not s.composite and s.kind != "choice"]


# ============================================================================== виконання
class Run:
    def __init__(self, m, context=None, trace=False):
        self.m = m
        self.ctx = dict(context or {})
        self.active = set()
        self.region_done = set()
        self.pool = []          # (час, порядок, подія)
        self.deferred = []
        self.completion = []
        self.timers = []        # (час, порядок, стан, перехід)
        self.now = 0
        self.seq = 0
        self.log = []
        self.actions = []
        self.events_log = []
        self.nondet = []
        self.trace = trace
        self.started = False
        self.history = {}

    # --- інтерфейс для OCL
    def nav(self, ref, name, pre):
        raise OclError("навігація не підтримується в умовах автомата")

    def all_instances(self, cls, pre=False):
        raise OclError("allInstances не підтримується")

    def is_new(self, r):
        return False

    def enum_ok(self, e, lit):
        return True

    def fn(self, name, args):
        if name in ("в", "oclIsInState"):
            return args[0] in self.active
        raise OclError(f"невідома функція {name}()")

    def guard_ok(self, t):
        if not t.guard:
            return True
        if t.ast is None:
            return False
        env = {s: s for s in self.m.states}
        env.update({k: k for k in ("картка", "готівка", "гаманець", "клієнт", "оператор")})
        env.update(self.ctx)
        try:
            return bool(Evaluator(self).ev(t.ast, env))
        except OclError:
            return False

    # --- вхід / вихід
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
            self.actions.append(f"перервано do/{st.do}")
        self.active.discard(name)
        self.timers = [x for x in self.timers if x[2] != name]
        heapq.heapify(self.timers)
        self.completion = [c for c in self.completion if c != name]

    def fire(self, t):
        src = t.src.split("[")[0]
        dst = t.dst.split("[")[0]
        # найменший спільний предок (для зовнішнього переходу джерело й ціль виходять)
        anc_s = [src] + self.m.ancestors(src)
        anc_d = [dst] + self.m.ancestors(dst)
        lca = next((a for a in self.m.ancestors(src) if a in anc_d), None)
        if src == dst:
            lca = self.m.parent(src)
        # вийти з дитини LCA на шляху до джерела
        top_exit = src
        for a in anc_s:
            if self.m.parent(a) == lca:
                top_exit = a
                break
        self.exit(top_exit)
        for e in t.effects:
            self.actions.append(f"{t.event or 'завершення'}/{e}")
        if "[H" in t.dst:
            rg = self.m.states[dst].regions[0]
            h = self.history.get(rg.name)
            self.enter(dst)
            if h and h not in self.active:
                # вхід за історією замість початкового стану
                for s in list(self.active):
                    if s != dst and dst in self.m.ancestors(s):
                        self.exit(s)
                self.enter(h)
        else:
            self.enter(dst, dst)

    # --- крок RTC
    def enabled(self, event):
        """Повертає (переходи, відкладено?) за правилом «внутрішнє перекриває зовнішнє»."""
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
        # конфлікти: переходи з перетином множин виходу — залишити внутрішніший
        final = []
        for t in chosen:
            src = t.src.split("[")[0]
            if any(self.m.is_desc(src, f.src.split("[")[0]) or self.m.is_desc(f.src.split("[")[0], src) for f in final):
                continue
            final.append(t)
        return final, deferred

    def dispatch(self, event, src="пул"):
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
            outcome = "відкладено"
        else:
            outcome = "відкинуто"
        self.events_log.append({"час": self.now, "подія": event, "джерело": src, "до": before,
                                "результат": outcome, "після": self.status(), "дії": list(self.actions),
                                "конфігурація": sorted(self.active)})
        changed = bool(ts)
        # події завершення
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
                self.events_log.append({"час": self.now, "подія": f"завершення({st})", "джерело": "завершення",
                                        "до": None, "результат": f"{cand[0].src}→{cand[0].dst}",
                                        "після": self.status(), "дії": list(self.actions),
                                        "конфігурація": sorted(self.active)})
        entry = self.events_log[-1] if src != "завершення" else None
        if changed and self.deferred:
            evs, self.deferred = self.deferred, []
            for e in evs:
                self.dispatch(e, "відкладена")
        if src == "пул":
            # статус після повного кроку (з подіями завершення й повторною обробкою відкладених)
            for e in reversed(self.events_log):
                if e["джерело"] == "пул":
                    e["після_кроку"] = self.status()
                    break

    def start(self, event=None):
        rg = self.m.top
        dst, effs, _, ev = rg.initial
        self.actions = [f"init/{e}" for e in effs]
        self.enter(dst, dst)
        self.started = True
        self.events_log.append({"час": self.now, "подія": event or "(старт)", "джерело": "пул", "до": "[*]",
                                "результат": f"[*]→{dst}", "після": self.status(), "дії": list(self.actions),
                                "конфігурація": sorted(self.active)})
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
                    self.actions = [f"завершено do/{self.m.states[st].do}"]
                    self.completion.append(st)
                    while self.completion:
                        c = self.completion.pop(0)
                        cand = [t for t in self.m.trans if t.src == c and not t.event and self.guard_ok(t)]
                        if cand and c in self.active:
                            self.fire(cand[0])
                    self.events_log.append({"час": tm, "подія": f"завершення({st})", "джерело": "час", "до": None,
                                            "результат": "do завершено", "після": self.status(),
                                            "дії": list(self.actions), "конфігурація": sorted(self.active)})
                    if self.deferred:
                        evs, self.deferred = self.deferred, []
                        for e in evs:
                            self.dispatch(e, "відкладена")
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
                self.events_log.append({"час": tm, "подія": tr.event, "джерело": "час", "до": None,
                                        "результат": f"{tr.src}→{tr.dst}", "після": self.status(),
                                        "дії": list(self.actions), "конфігурація": sorted(self.active)})
                if self.deferred:
                    evs, self.deferred = self.deferred, []
                    for e in evs:
                        self.dispatch(e, "відкладена")
        self.now = max(self.now, t)

    STATUSES = None

    def status(self):
        st = [s for s in sorted(self.active) if self.STATUSES is None or s in self.STATUSES]
        if self.STATUSES is not None:
            return ",".join(st) if st else ("[*]" if not self.active else getattr(self, "last_status", "[завершено]"))
        leaves = [s for s in st if not self.m.states[s].composite]
        return ",".join(leaves)


def run_scenario(m, sc, statuses=None):
    r = Run(m, sc.get("контекст", {}))
    r.STATUSES = statuses
    init_ev = m.top.initial[3] if m.top.initial else ""
    for tm, ev in sc["події"]:
        r.advance(tm)
        if not r.started:
            if not init_ev or ev == init_ev:
                r.start(ev)
                continue
        r.dispatch(ev)
    r.advance(sc.get("кінець", sc["події"][-1][0]))
    return r


# ============================================================================== статичні перевірки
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
    return True   # складні умови вважаються виключними (перевіряються динамічно)


def check(m, contracts=None, statuses=None):
    F = []

    def add(rule, line, msg, sev="помилка"):
        F.append({"правило": rule, "рядок": line, "серйозність": sev, "опис": msg})

    for no, msg in m.errors:
        add("СА0", no, msg)
    # СА1 — початкові псевдостани регіонів
    for rg in m.regions:
        real = [s for s in rg.states if s.kind == "state"]
        if real and not rg.initial:
            entered_directly = all(any(t.dst.split("[")[0] == s.name and m.parent(t.src.split("[")[0]) != (rg.owner.name if rg.owner else None)
                                       for t in m.trans) for s in real)
            if not entered_directly:
                add("СА1", real[0].line, f"регіон {rg.name}: немає початкового псевдостану — вхід у регіон за "
                                         f"замовчуванням не визначений")
    # СА2 — досяжність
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
            add("СА2", s.line, f"стан «{s.name}» недосяжний з початкового стану")
    # СА3 — тупикові стани
    for s in m.states.values():
        if s.kind != "state" or s.composite:
            continue
        outs = [t for t in m.trans if t.src.split("[")[0] in [s.name] + m.ancestors(s.name)]
        if not outs and s.region.owner is None:
            add("СА3", s.line, f"стан «{s.name}» не має вихідних переходів і не є кінцевим", "попередження")
    # СА4 — конфлікти (недетермінованість)
    by = {}
    for t in m.trans:
        by.setdefault((t.src, t.event), []).append(t)
    for (src, ev), ts in by.items():
        for i in range(len(ts)):
            for j in range(i + 1, len(ts)):
                if not guards_exclusive(ts[i].guard, ts[j].guard):
                    add("СА4", ts[j].line, f"переходи з «{src}» за «{ev or 'завершенням'}» (рядки {ts[i].line}, "
                                           f"{ts[j].line}) не мають взаємовиключних умов — недетермінованість")
    # СА6 — відкладені події
    for s in m.states.values():
        for e in s.defer:
            handlers = [t for t in m.trans if t.event == e]
            if not handlers:
                add("СА6", s.line, f"стан «{s.name}» відкладає «{e}», але жоден перехід цю подію не обробляє")
            own = [t for t in handlers if t.src.split("[")[0] == s.name]
            if own:
                add("СА6", s.line, f"стан «{s.name}» і відкладає «{e}», і має перехід за нею — відкладення "
                                   f"ніколи не застосується", "попередження")
    # СА7 — патерни doActivity [Elekes et al., 2024]
    for s in m.states.values():
        if s.do:
            if any(t.src == s.name and not t.event for t in m.trans):
                add("СА7", s.line, f"«{s.name}»: do/{s.do} із переходом завершення — стан не завершиться, доки "
                                   f"діяльність не закінчиться; зовнішні події не прискорять перехід", "попередження")
            if s.composite:
                add("СА7", s.line, f"«{s.name}»: do/{s.do} у складеному стані виконується паралельно з підстанами — "
                                   f"можливі гонки", "попередження")
            ev_here = [t.event for t in m.trans if t.src == s.name and t.event]
            if ev_here:
                add("СА7", s.line, f"«{s.name}»: do/{s.do} переривається подіями {', '.join(sorted(set(ev_here)))} "
                                   f"— перевірте, чи допустиме переривання", "попередження")
    # СА10 — некоректні переходи з кінцевих станів
    for t in m.trans:
        if m.states[t.src.split("[")[0]].kind == "final":
            add("СА10", t.line, "перехід з кінцевого стану")
    # СА5 — матриця «стан × подія»
    events = sorted({t.event for t in m.trans if t.event and not t.event.startswith("after")})
    matrix = {}
    for s in m.leaves():
        if s.kind != "state":
            continue
        row = {}
        for e in events:
            chain = [s.name] + m.ancestors(s.name)
            h = (None, "відкинуто")
            for c in chain:
                if any(t.src.split("[")[0] == c and t.event == e for t in m.trans):
                    h = (c, "перехід")
                    break
                if e in m.states[c].defer:
                    h = (c, "відкладено")
                    break
            row[e] = h[1] if h[0] is None or h[0] == s.name else f"{h[1]} ({h[0]})"
        matrix[s.name] = row
    # СА8 — узгодженість з контрактами
    if contracts and statuses:
        for c in contracts:
            if not c.event:
                continue
            pre = " ".join(t for (_, _, t, _) in c.pre)
            allowed = set(re.findall(r"статус\s*=\s*" + W + r"::(" + W + r")", pre))
            targets = set()

            def walk(nodes):
                for (_, t, kids) in nodes:
                    mm = re.match(r"встановити\s+" + W + r"\.статус\s*:=\s*" + W + r"::(" + W + r")", t)
                    if mm:
                        targets.add(mm.group(1))
                    walk(kids)
            walk(c.effect)
            if not targets:
                continue
            for s in sorted(allowed):
                if s not in m.states:
                    add("СА8", 0, f"контракт {c.name}: стан «{s}» передумови відсутній в автоматі")
                    continue
                chain = [s] + m.ancestors(s)
                ts = [t for t in m.trans if t.src.split("[")[0] in chain and t.event == c.event]
                if not ts:
                    if any(c.event in m.states[x].defer for x in chain):
                        add("СА8", 0, f"контракт {c.name} дозволяє «{c.event}» у стані «{s}», а автомат її відкладає",
                            "попередження")
                    else:
                        add("СА8", 0, f"контракт {c.name} дозволяє «{c.event}» у стані «{s}», а автомат її відкидає")
                    continue
                reach_st = set()
                for t in ts:
                    d = t.dst.split("[")[0]
                    reach_st |= {x for x in m.states if m.is_desc(x, d) and x in statuses} | ({d} & set(statuses))
                    reach_st |= {a for a in m.ancestors(d) if a in statuses}
                if not (reach_st & targets):
                    add("СА8", ts[0].line, f"контракт {c.name}: «{c.event}» зі стану «{s}» веде до "
                                           f"{', '.join(sorted(reach_st)) or '—'}, а контракт встановлює "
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
    c.add_argument("--statuses", default="СтатусЗамовлення")
    c.add_argument("--json")
    r = sub.add_parser("run")
    r.add_argument("sm")
    r.add_argument("scenario")
    r.add_argument("--model")
    r.add_argument("--statuses", default="СтатусЗамовлення")
    d = sub.add_parser("diff")
    d.add_argument("a")
    d.add_argument("b")
    d.add_argument("scenarios", nargs="+")
    d.add_argument("--model")
    d.add_argument("--statuses", default="СтатусЗамовлення")
    d.add_argument("--json")
    a = ap.parse_args()

    statuses = None
    if getattr(a, "model", None):
        from model_evolution_uk import parse_domain
        statuses = set(parse_domain(a.model)["enums"].get(a.statuses, []))

    if a.cmd == "check":
        m = Machine(a.sm)
        contracts = None
        if a.contracts:
            from ssd_check_uk import parse_contracts
            contracts = parse_contracts(a.contracts)[1]
        F, matrix, events = check(m, contracts, statuses)
        comp = [s for s in m.states.values() if s.composite]
        nreg = sum(len(s.regions) for s in comp)
        print(f"Автомат {m.path.name}: станів {sum(1 for s in m.states.values() if s.kind == 'state')} "
              f"(складених {len(comp)}, регіонів у них {nreg}), переходів {len(m.trans)}, "
              f"подій {len(events)}, відкладень {sum(len(s.defer) for s in m.states.values())}")
        print("\nМатриця «стан × подія» (п — перехід, в — відкладено, · — відкинуто; у дужках — стан-власник):")
        short = {"перехід": "п", "відкладено": "в", "відкинуто": "·"}
        print("  стан | " + " | ".join(events))
        handled = 0
        for s, row in matrix.items():
            cells = []
            for e in events:
                v = row[e]
                k = v.split(" ")[0]
                own = v[len(k):].strip(" ()")
                cells.append(short[k] + (f"({own})" if own else ""))
                handled += k != "відкинуто"
            print(f"  {s} | " + " | ".join(cells))
        total = len(matrix) * len(events)
        print(f"  оброблено або відкладено: {handled} з {total} пар")
        print("\nЗауваження:")
        for f in sorted(F, key=lambda f: (int(re.sub(r'\D', '', f['правило']) or 0), f["рядок"])):
            print(f"  [{f['правило']}] рядок {f['рядок']} {f['серйозність']}: {f['опис']}")
        errs = sum(1 for f in F if f["серйозність"] == "помилка")
        by = {}
        for f in F:
            by[f["правило"]] = by.get(f["правило"], 0) + 1
        print(f"\nПідсумок: помилок {errs}, попереджень {len(F) - errs}; "
              + (", ".join(f"{k} — {v}" for k, v in sorted(by.items(), key=lambda kv: int(kv[0][2:] or 0))) or "зауважень немає"))
        if a.json:
            Path(a.json).write_text(json.dumps({"помилок": errs, "попереджень": len(F) - errs, "за_правилами": by,
                                                "станів": sum(1 for s in m.states.values() if s.kind == 'state'),
                                                "переходів": len(m.trans), "матриця": matrix, "зауваження": F,
                                                "оброблено_пар": handled, "усього_пар": total},
                                               ensure_ascii=False, indent=1), encoding="utf-8")
        return 1 if errs else 0

    if a.cmd == "run":
        m = Machine(a.sm)
        sc = json.loads(Path(a.scenario).read_text(encoding="utf-8"))
        rr = run_scenario(m, sc, statuses)
        print(f"Сценарій {Path(a.scenario).name}: {sc.get('назва', '')}; контекст {sc.get('контекст', {})}")
        print("  час | подія | джерело | результат | статус після | дії")
        for e in rr.events_log:
            print(f"  {e['час']:>3} | {e['подія']} | {e['джерело']} | {e['результат']} | {e['після']} | "
                  f"{', '.join(e['дії'])}")
        print(f"  кінцева конфігурація: {', '.join(sorted(rr.active)) or '—'}; відкладені: {rr.deferred or '—'}")
        amb = sorted({e["після"] for e in rr.events_log if "," in str(e["після"])})
        for a_ in amb:
            print(f"  [СА9] неоднозначна проєкція конфігурації на перелік статусів: {a_}")
        for n in rr.nondet:
            print(f"  НЕДЕТЕРМІНОВАНІСТЬ: час {n[0]}, подія {n[1]}, стан {n[2]}, рядки {n[3]}")
        return 0

    if a.cmd == "diff":
        ma, mb = Machine(a.a), Machine(a.b)
        out, ndiff = [], 0
        print(f"Диференційне виконання: A = {ma.path.name}, B = {mb.path.name}")
        for p in a.scenarios:
            sc = json.loads(Path(p).read_text(encoding="utf-8"))
            ra, rb = run_scenario(ma, sc, statuses), run_scenario(mb, sc, statuses)
            la = [(e["подія"], e.get("після_кроку", e["після"])) for e in ra.events_log if e["джерело"] == "пул"]
            lb = [(e["подія"], e.get("після_кроку", e["після"])) for e in rb.events_log if e["джерело"] == "пул"]
            sa = [x[1] for x in la]
            sb = [x[1] for x in lb]
            sa.append(ra.status())
            sb.append(rb.status())
            same = sa == sb
            ndiff += not same
            print(f"\n  {Path(p).name}: {sc.get('назва', '')} — {'збігаються' if same else 'РОЗБІЖНІСТЬ'}")
            print(f"    A: {' → '.join(dict.fromkeys(sa))}")
            print(f"    B: {' → '.join(dict.fromkeys(sb))}")
            if not same:
                for (ea, xa), (eb, xb) in zip(la, lb):
                    if xa != xb:
                        print(f"    перша розбіжність: подія «{ea}»/«{eb}»: A → {xa}, B → {xb}")
                        break
            out.append({"сценарій": Path(p).name, "назва": sc.get("назва", ""), "збіг": same,
                        "A": sa, "B": sb, "відкладено_B": sum(1 for e in rb.events_log if e["результат"] == "відкладено"),
                        "відкинуто_A": sum(1 for e in ra.events_log if e["результат"] == "відкинуто"),
                        "відкинуто_B": sum(1 for e in rb.events_log if e["результат"] == "відкинуто")})
        print(f"\nПідсумок: сценаріїв {len(a.scenarios)}, розбіжностей {ndiff}")
        if a.json:
            Path(a.json).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())

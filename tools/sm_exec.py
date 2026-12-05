"""Interpreter of UML state machines written in PlantUML, with simplified PSSM semantics (section 3.3).

  python tools/sm_exec.py <machine.puml> [--timing <out.puml>]

Implemented (a flat machine without hierarchy or orthogonal regions):
  * an event pool (FIFO) and run-to-completion (RTC) steps: one event is processed per step;
  * state completion events take priority over other events in the pool;
  * order of a transition step: exit of the source (interrupting doActivity) → effect → entry of the target (starting doActivity);
  * time events after(N min): scheduled on entering a state, cancelled on leaving it;
  * doActivity lasts a given number of minutes; on completion it raises the state completion event;
  * an event without an enabled transition is discarded unless the state defers it;
  * a transition to the final state terminates the machine.
Scenarios are lists of (time, event) external events; model time is discrete, in minutes.
"""
import heapq
import re
import sys
from pathlib import Path

DO_DURATION = {"cooking": 20}          # behavior library: doActivity duration, min
TRANS = re.compile(r"^\s*(\[\*\]|\S+)\s+-+>\s+(\[\*\]|\S+)\s*(?::\s*(.+))?$")
BEHAV = re.compile(r"^\s*state\s+(\S+)\s*:\s*(entry|exit|do|defer)\s*/\s*(\S+)")


def load(path):
    trans, behav = [], {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        b = BEHAV.match(line)
        if b:
            behav.setdefault(b.group(1), {})[b.group(2)] = b.group(3)
            continue
        m = TRANS.match(line)
        if m and not line.lstrip().startswith("'"):
            label = (m.group(3) or "").strip()
            trig, _, eff = label.partition("/")
            g = re.search(r"\[([^\]]*)\]", trig)
            trig = re.sub(r"\[[^\]]*\]", "", trig)
            trans.append({"src": m.group(1), "dst": m.group(2), "trigger": trig.strip(), "effect": eff.strip(),
                          "guard": g.group(1).strip() if g else ""})
    return trans, behav


class Machine:
    def __init__(self, trans, behav, log):
        self.trans, self.behav, self.log = trans, behav, log
        self.state, self.done, self.seq = None, False, 0
        self.pool = []          # (time, priority, order, event)
        self.timers = {}        # time event -> ticket
        self.do = None          # (name, end time, ticket)
        self.timeline = []      # (time, state) for the timing diagram
        self.do_line = []       # (time, doActivity state)
        self.deferred = []      # deferred events

    def put(self, t, event, prio=1):
        self.seq += 1
        heapq.heappush(self.pool, (t, prio, self.seq, event))
        return self.seq

    def enter(self, t, s):
        self.state = s
        self.timeline.append((t, s))
        if self.deferred and self.behav.get(s, {}).get("defer") not in self.deferred:
            for ev in self.deferred:
                self.log(t, f"deferred event «{ev}» returned to the pool")
                self.put(t, ev, prio=1)
            self.deferred = []
        if s == "[*]":
            self.done = True
            self.log(t, "machine terminated (final state)")
            return
        b = self.behav.get(s, {})
        if "entry" in b:
            self.log(t, f"entry {s} / {b['entry']}")
        if "do" in b:
            dur = DO_DURATION.get(b["do"], 0)
            tk = self.put(t + dur, f"⟨completion do {b['do']}⟩", prio=0)
            self.do = (b["do"], t + dur, tk)
            self.do_line.append((t, "running"))
            self.log(t, f"doActivity {b['do']} started (will take {dur} min)")
        for tr in self.trans:
            m = re.match(r"after\((\d+)", tr["trigger"])
            if tr["src"] == s and m:
                self.timers[tr["trigger"]] = self.put(t + int(m.group(1)), tr["trigger"], prio=1)
        if "do" not in b and any(tr["src"] == s and tr["trigger"] == "" for tr in self.trans):
            self.put(t, f"⟨completion of state {s}⟩", prio=0)   # completion events have priority

    def exit(self, t, s):
        if self.do:
            name, end, tk = self.do
            self.pool = [e for e in self.pool if e[2] != tk]
            heapq.heapify(self.pool)
            if end > t:
                self.log(t, f"doActivity {name} INTERRUPTED on leaving state {s}")
                self.do_line.append((t, "interrupted"))
            self.do = None
        for trig, tk in list(self.timers.items()):
            self.pool = [e for e in self.pool if e[2] != tk]
            heapq.heapify(self.pool)
            self.log(t, f"time event {trig} cancelled")
            del self.timers[trig]
        b = self.behav.get(s, {})
        if "exit" in b:
            self.log(t, f"exit {s} / {b['exit']}")

    def fire(self, t, tr):
        self.exit(t, tr["src"])
        if tr["effect"]:
            self.log(t, f"effect / {tr['effect']}")
        self.enter(t, tr["dst"])

    def step(self):
        t, prio, tk, ev = heapq.heappop(self.pool)
        if not self.done and not ev.startswith("⟨"):
            COVER.add((self.state, ev))
        if self.done:
            self.log(t, f"event «{ev}» discarded: machine terminated")
            return
        if ev.startswith("⟨completion"):
            if ev.startswith("⟨completion do"):
                name = self.do[0] if self.do else "?"
                self.do = None
                self.do_line.append((t, "finished"))
                self.log(t, f"doActivity {name} finished → completion event of state {self.state}")
            cand = [tr for tr in self.trans if tr["src"] == self.state and tr["trigger"] == ""]
            if not cand:
                self.log(t, f"   no completion transition from state {self.state} — event discarded")
                return
            self.log(t, f"RTC step: completion event of state {self.state} → {cand[0]['dst']}")
            self.fire(t, cand[0])
            return
        if ev.startswith("after("):
            self.timers.pop(ev, None)
        cand = [tr for tr in self.trans if tr["src"] == self.state and tr["trigger"] == ev]
        if not cand:
            if self.behav.get(self.state, {}).get("defer") == ev:
                self.deferred.append(ev)
                self.log(t, f"event «{ev}» in state {self.state}: DEFERRED (defer)")
                return
            self.log(t, f"event «{ev}» in state {self.state}: no enabled transition — DISCARDED")
            return
        self.log(t, f"RTC step: event «{ev}»: {self.state} → {cand[0]['dst']}")
        self.fire(t, cand[0])

    def run(self, external):
        init = next(tr for tr in self.trans if tr["src"] == "[*]")
        self.log(0, f"initial step: [*] → {init['dst']} ({init['trigger']})")
        self.enter(0, init["dst"])
        for item in external:
            t, ev = item[0], item[1]
            self.put(t, ev, prio=item[2] if len(item) > 2 else 2)   # by default after time events
        while self.pool:
            self.step()


COVER = set()

SCENARIOS = {
    "S1 successful delivery": [(5, "paymentConfirmed"), (7, "merchantAccepted"), (30, "courierPickedUp"),
                            (55, "confirmDelivery")],
    "S2 payment time-out": [],
    "S3 cancellation during cooking": [(5, "paymentConfirmed"), (6, "merchantAccepted"), (10, "cancel")],
    "S4 event without a transition": [(5, "paymentConfirmed"), (6, "merchantAccepted"), (20, "courierPickedUp"),
                              (25, "cancel"), (40, "confirmDelivery")],
    "S6 courier before the order is ready": [(5, "paymentConfirmed"), (6, "merchantAccepted"), (20, "courierPickedUp"),
                                     (40, "confirmDelivery")],
    "S5a payment at the time-out moment, time event first": [(15, "paymentConfirmed")],
    "S5b payment at the time-out moment, payment first": [(15, "paymentConfirmed", 0)],
}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    trans, behav = load(sys.argv[1])
    print(f"Machine: {Path(sys.argv[1]).name}; transitions {len(trans)}; states with behavior {len(behav)}")
    keep = {}
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None
    for name, ext in SCENARIOS.items():
        if only and name.split()[0] not in only:
            continue
        print(f"== {name}")
        m = Machine(trans, behav, lambda t, s: print(f"   t={t:>2} min  {s}"))
        m.run(ext)
        print(f"   result: " + (f"machine terminated from state {m.timeline[-2][1]}" if m.done
                                     else f"machine remains in state {m.state}"))
        keep[name] = m
    if "--coverage" in sys.argv:
        states = sorted({tr["src"] for tr in trans if tr["src"] != "[*]"} | {tr["dst"] for tr in trans if tr["dst"] != "[*]"})
        events = sorted({tr["trigger"] for tr in trans if tr["trigger"] and tr["src"] != "[*]"})
        live = [s for s in states if any(tr["src"] == s and tr["dst"] != "[*]" for tr in trans)]
        total = [(s, e) for s in live for e in events]
        fired = [(s, e) for s, e in total if any(tr["src"] == s and tr["trigger"] == e for tr in trans)]
        cov = [x for x in total if x in COVER]
        print(f"Coverage of state × event pairs (states with outgoing transitions: {len(live)}, events: {len(events)}):")
        print(f"   pairs in total {len(total)}; with a transition {len(fired)}, without {len(total) - len(fired)}")
        print(f"   covered by scenarios: {len(cov)} of {len(total)} "
              f"(with a transition {len([x for x in cov if x in fired])} of {len(fired)}, "
              f"without {len([x for x in cov if x not in fired])} of {len(total) - len(fired)})")
    if "--matrix" in sys.argv:
        from collections import deque
        init = next(tr["dst"] for tr in trans if tr["src"] == "[*]")
        paths, q = {init: []}, deque([init])
        while q:                                   # shortest paths to the states by external events
            s = q.popleft()
            for tr in trans:
                if tr["src"] == s and not tr["trigger"].startswith("after") \
                        and tr["dst"] not in paths and tr["dst"] != "[*]":
                    paths[tr["dst"]] = paths[s] + [tr["trigger"]]
                    q.append(tr["dst"])
        events = sorted({tr["trigger"] for tr in trans if tr["trigger"] and tr["src"] != "[*]"})
        live = [s for s in paths if any(tr["src"] == s and tr["dst"] != "[*]" for tr in trans)]
        print("State × event matrix (automatic scenarios: path to the state, then the event):")
        print(f"   {'state':<16}" + "".join(f"{e[:11]:<13}" for e in events))
        stats = {"fired": 0, "discarded": 0, "deferred": 0}
        for s in live:
            row = []
            for e in events:
                log = []
                m = Machine(trans, behav, lambda tt, msg: log.append(msg))
                ext, k = [], 0
                for ev in paths[s]:                    # "" is a completion transition: wait 30 min
                    k += 30 if ev == "" else 1
                    if ev:
                        ext.append((k, ev))
                k += 30 if paths[s] and paths[s][-1] == "" else 1
                ext.append((k, e))
                if e.startswith("after("):
                    ext = ext[:-1]                     # a time event occurs by itself
                m.run(ext)
                last = [x for x in log if f"«{e}»" in x]
                if any("DISCARDED" in x for x in last) or (e.startswith("after(") and not any("RTC step" in x and e in x for x in log)):
                    row.append("—"); stats["discarded"] += 1
                elif any("DEFERRED" in x for x in last):
                    row.append("defer"); stats["deferred"] += 1
                else:
                    tgt = next((x.split("→ ")[-1] for x in log if "RTC step" in x and f"«{e}»" in x), "?")
                    row.append(tgt[:11]); stats["fired"] += 1
            print(f"   {s:<16}" + "".join(f"{c:<13}" for c in row))
        print(f"   combinations {len(live) * len(events)}: fired {stats['fired']}, "
              f"discarded {stats['discarded']}, deferred {stats['deferred']}")
    if "--timing" in sys.argv:
        m = keep["S3 cancellation during cooking"]
        out = ["@startuml fig_timing", "skinparam monochrome true", "skinparam defaultFontName \"Arial\"",
               "concise \"Order\" as Z", "concise \"doActivity cooking\" as D", "scale 2 as 30 pixels"]
        events = sorted(set([t for t, _ in m.timeline] + [t for t, _ in m.do_line]))
        for t in events:
            out.append(f"@{t}")
            for tt, s in m.timeline:
                if tt == t:
                    if s != "[*]":
                        out.append(f"Z is {s}")
            for tt, s in m.do_line:
                if tt == t:
                    out.append(f"D is {s}")
        if not any(t == 0 for t, _ in m.do_line):
            out.insert(out.index("@0") + 1, "D is {-}")
        out += ["@26", "D is {-}", "@enduml"]
        Path(sys.argv[sys.argv.index("--timing") + 1]).write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

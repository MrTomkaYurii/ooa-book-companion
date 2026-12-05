"""Checking use case specifications and user stories by executing scenarios on a state machine (section 4.3).

  python tools/spec_check.py uc      <specs.md>        <requirements.json> <machine.puml> <diagram.puml>... [--summary f]
  python tools/spec_check.py stories <stories.feature> <requirements.json> <machine.puml> <diagram.puml>... [--summary f]
  [--var name=value ...] — values for guards of the form "x = v", "x <> v" (section 5.4)

Use case specifications (A. Cockburn's template, markup of section 4.3): mandatory sections; correspondence to the
use case model (use case, primary actor); form of the steps; conditions outside the main scenario; number of steps;
extensions (step reference, ending); tracing to requirements and coverage of the use case requirements;
executability of the main scenario and extensions on the state machine (events in {braces}).
Stories: the template "As a <role>, I want <action>, so that <goal>"; the role is an actor; atomicity; vague terms;
link with a use case and requirements; Gherkin acceptance criteria (Given / When / Then / And) executed on the machine.
Defect codes SpR1–SpR8 (specifications) and StoryR1–StoryR9 (stories) — table 4.35.
"""
import json
import re
import sys
from collections import Counter, deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from sm_exec import load as load_sm  # noqa: E402
from uc_check import parse as parse_uc  # noqa: E402
from req_check import VAGUE, NONSINGULAR  # noqa: E402

UI = re.compile(r"\b(?:click\w*|press\w*|button\w*|screen\w*|types|menu|form)\b|database", re.I)
SECTIONS = ["Level", "Primary actor", "Stakeholders and interests", "Preconditions", "Minimal guarantees",
            "Success guarantees", "Trigger", "Main scenario", "Extensions"]


class Automaton:
    def __init__(self, path, env=None):
        self.trans, self.behav = load_sm(path)
        self.env = env or {}
        self.init = next(t["dst"] for t in self.trans if t["src"] == "[*]")
        self.states = {t["src"] for t in self.trans} | {t["dst"] for t in self.trans}
        self.states.discard("[*]")
        self.events = {t["trigger"] for t in self.trans if t["trigger"]} | \
            {b["defer"] for b in self.behav.values() if "defer" in b}
        self.actions = {x.strip() for t in self.trans if t["effect"] for x in t["effect"].split(";")} | \
            {v for b in self.behav.values() for k, v in b.items() if k in ("entry", "exit")}

    def enabled(self, t):
        """Guard of the form "x = v" or "x <> v" by the --var values; no guard means true."""
        g = t.get("guard", "")
        if not g:
            return True
        m = re.fullmatch(r"\s*(\S+)\s*(=|<>)\s*(\S+)\s*", g)
        if not m or m.group(1) not in self.env:
            return False
        return (self.env[m.group(1)] == m.group(3)) == (m.group(2) == "=")

    def path_to(self, target):
        """The shortest sequence of events from the initial state to the target."""
        q, seen = deque([(self.init, [])]), {self.init}
        while q:
            s, p = q.popleft()
            if s == target:
                return p
            for t in self.trans:
                if t["src"] == s and t["trigger"] and self.enabled(t) and t["dst"] not in seen:
                    seen.add(t["dst"])
                    q.append((t["dst"], p + [t["trigger"]]))
        return None

    def run(self, state, events):
        """Executes events; returns (state, actions, log, rejected)."""
        acts, log, rejected, deferred = [], [], [], []

        def dispatch(s, ev):
            tr = next((t for t in self.trans if t["src"] == s and t["trigger"] == ev and self.enabled(t)), None)
            if tr is None:
                if self.behav.get(s, {}).get("defer") == ev:
                    deferred.append(ev)
                    log.append(f"{ev}: deferred in \"{s}\"")
                    return s
                rejected.append((s, ev))
                log.append(f"{ev}: DISCARDED in \"{s}\"")
                return s
            for a in (self.behav.get(s, {}).get("exit"), tr["effect"], self.behav.get(tr["dst"], {}).get("entry")):
                if a:
                    acts.extend(x.strip() for x in a.split(";"))
            log.append(f"{ev}: {s} → {tr['dst']}")
            s = tr["dst"]
            if deferred and self.behav.get(s, {}).get("defer") not in deferred:
                again = deferred[:]
                deferred.clear()
                for d in again:
                    s = dispatch(s, d)
            return s
        for ev in events:
            state = dispatch(state, ev)
        return state, acts, log, rejected


def states_in(text):
    return re.findall(r'"([^"]+)"', text)


def parse_specs(text):
    specs = []
    for block in re.split(r"^# ", text, flags=re.M)[1:]:
        lines = block.splitlines()
        m = re.match(r"(UC\d+)\s+(.*)", lines[0])
        sp = {"id": m.group(1), "name": m.group(2).strip(), "sec": {}, "steps": [], "ext": []}
        cur = None
        for ln in lines[1:]:
            h = re.match(r"^([A-Z][^:]{2,40}):\s*(.*)$", ln)
            if h and h.group(1) in SECTIONS + ["Requirements"]:
                cur = h.group(1)
                sp["sec"][cur] = h.group(2).strip()
                continue
            if cur == "Main scenario" and (s := re.match(r"^(\d+)\.\s+(.*)", ln)):
                sp["steps"].append((int(s.group(1)), s.group(2)))
            elif cur == "Extensions":
                e = re.match(r"^(\*|\d+)([a-z])\.\s+(.*)", ln)
                if e:
                    sp["ext"].append({"at": e.group(1), "label": e.group(1) + e.group(2), "cond": e.group(3),
                                      "steps": []})
                elif (s := re.match(r"^\s+\d+\.\s+(.*)", ln)) and sp["ext"]:
                    sp["ext"][-1]["steps"].append(s.group(1))
            elif cur and ln.strip() and not ln.startswith("#"):
                sp["sec"][cur] = (sp["sec"][cur] + " " + ln.strip()).strip()
        specs.append(sp)
    return specs


def events_of(text):
    return re.findall(r"\{([^}]+)\}", text)


def check_uc(args, spec_text, req, sm, ucm):
    issues, stats = [], Counter()
    actors = set(ucm["actors"].values())
    cases = {n.split()[0]: (a, n) for a, n in ucm["cases"].items() if re.match(r"UC\d+", n)}
    assoc = {(x, y) for x, y in ucm["assoc"]} | {(y, x) for x, y in ucm["assoc"]}
    req_ids = {r["id"] for r in req["system_requirements"]}
    by_uc = {}
    for r in req["system_requirements"]:
        for t in r.get("trace", []):
            if t.startswith("uc:"):
                by_uc.setdefault(t[3:], set()).add(r["id"])
    specs = parse_specs(spec_text)
    runs = []
    for sp in specs:
        uid = sp["id"]

        def bad(code, text):
            issues.append((uid, code, text))
            stats[code] += 1
        miss = [s for s in SECTIONS if not sp["sec"].get(s) and not (s == "Main scenario" and sp["steps"])
                and not (s == "Extensions" and sp["ext"])]
        if miss:
            bad("SpR1", "missing sections: " + ", ".join(miss))
        actor = sp["sec"].get("Primary actor", "").split(" (")[0].strip()
        if uid not in cases:
            bad("SpR2", f"use case {uid} is not in the use case model")
        elif actor:
            alias = next((a for a, n in ucm["actors"].items() if n == actor), None)
            me = cases[uid][0]
            bases = [b for b, a in ucm["incl"] if a == me]
            if actor not in actors:
                bad("SpR2", f"primary actor \"{actor}\" is not an actor of the use case model")
            elif (alias, me) not in assoc and not any((alias, b) in assoc for b in bases):
                bad("SpR2", f"actor \"{actor}\" is linked to {uid} neither directly nor through include")
        subjects = {"The " + a.lower() for a in actors} | {"The system"}
        for n, st in sp["steps"]:
            first = st.split()[0]
            if not any(st.startswith(s) for s in subjects):
                bad("SpR3", f"step {n}: does not start with an actor or \"The system\": \"{st[:50]}…\"")
            if UI.search(st):
                bad("SpR3", f"step {n}: interface step or technical action: \"{st[:50]}…\"")
            if re.search(r"\bif\b", st.lower()):
                bad("SpR4", f"step {n}: a condition in the main scenario — it belongs in extensions")
            del first
        if not 3 <= len(sp["steps"]) <= 9:
            bad("SpR5", f"the main scenario has {len(sp['steps'])} steps (3–9 recommended)")
        nums = {n for n, _ in sp["steps"]}
        for e in sp["ext"]:
            if e["at"] != "*" and int(e["at"]) not in nums:
                bad("SpR6", f"extension {e['label']} refers to the non-existent step {e['at']}")
            last = e["steps"][-1] if e["steps"] else ""
            g = re.search(r"returns to step (\d+)", last)
            if not (g or re.search(r"ends in (success|failure)", last)):
                bad("SpR6", f"extension {e['label']}: no ending (return to a step or result)")
            elif g and int(g.group(1)) not in nums:
                bad("SpR6", f"extension {e['label']}: return to the non-existent step {g.group(1)}")
        mentioned = set(re.findall(r"SR-\d+", spec_text.split("# " + uid, 1)[1].split("\n# ", 1)[0]))
        for r in sorted(mentioned - req_ids):
            bad("SpR7", f"reference to the non-existent requirement {r}")
        for r in sorted(by_uc.get(uid, set()) - mentioned, key=lambda x: int(x[3:])):
            bad("SpR7", f"requirement {r} refers to {uid} but is not mentioned in the specification")
        # SpR8: execution on the state machine
        pre = states_in(sp["sec"].get("Preconditions", ""))
        start = pre[0] if pre else sm.init
        if start not in sm.states:
            bad("SpR8", f"precondition state \"{start}\" is absent from the state machine")
            continue
        main_ev = [(n, ev) for n, st in sp["steps"] for ev in events_of(st)]
        for _, ev in main_ev:
            if ev not in sm.events and not ev.startswith("after("):
                bad("SpR8", f"event {{{ev}}} is absent from the state machine")
        goal = [s for s in states_in(sp["sec"].get("Success guarantees", "")) if s in sm.states]
        end, acts, log, rej = sm.run(start, [ev for _, ev in main_ev])
        ok = not rej and (not goal or end == goal[0])
        runs.append((uid, "main", " → ".join(log) or "(no events)", end, ok))
        if rej:
            bad("SpR8", f"main scenario: event discarded ({', '.join(f'{e} in {s}' for s, e in rej)})")
        if goal and end != goal[0]:
            bad("SpR8", f"the main scenario ends in \"{end}\" while the success guarantee is \"{goal[0]}\"")
        mg = [s for s in states_in(sp["sec"].get("Minimal guarantees", "")) if s in sm.states]
        for e in sp["ext"]:
            k = int(e["at"]) if e["at"] != "*" else 1
            prefix = [ev for n, ev in main_ev if n < k]
            ext_ev = events_of(e["cond"]) + [ev for st in e["steps"] for ev in events_of(st)]
            last = e["steps"][-1] if e["steps"] else ""
            g = re.search(r"returns to step (\d+)", last)
            tail = [ev for n, ev in main_ev if g and n >= int(g.group(1))]
            end, acts, log, rej = sm.run(start, prefix + ext_ev + tail)
            explicit = [s for s in states_in(last) if s in sm.states]
            if explicit:
                exp = explicit[0]
            elif "in success" in last or g:
                exp = goal[0] if goal else None
            else:
                exp = mg[0] if mg else None
            ok = not rej and (exp is None or end == exp)
            runs.append((uid, e["label"], " → ".join(log) or "(no events)", end, ok))
            if rej:
                bad("SpR8", f"extension {e['label']}: event discarded "
                           f"({', '.join(f'{x} in {s}' for s, x in rej)})")
            if exp and end != exp:
                bad("SpR8", f"extension {e['label']} ends in \"{end}\", expected \"{exp}\"")
    return specs, issues, stats, runs


def parse_stories(text):
    stories = []
    for block in re.split(r"^Feature:\s*", text, flags=re.M)[1:]:
        lines = block.splitlines()
        m = re.match(r"(US-\d+)\s+(.*)", lines[0])
        st = {"id": m.group(1), "title": m.group(2), "text": "", "meta": "", "sc": []}
        for ln in lines[1:]:
            s = ln.strip()
            if s.startswith("As "):
                st["text"] = s
            elif st["text"] and not st["meta"] and not st["sc"] and s and not s.startswith(("Use case:", "Scenario:")):
                st["text"] += " " + s
            elif s.startswith("Use case:"):
                st["meta"] = s
            elif s.startswith("Scenario:"):
                st["sc"].append({"name": s[9:].strip(), "steps": []})
            elif st["sc"] and re.match(r"^(Given|When|Then|And)\b", s):
                st["sc"][-1]["steps"].append(s)
        stories.append(st)
    return stories


def check_stories(args, text, req, sm, ucm):
    issues, stats, runs = [], Counter(), []
    actors = {n.lower(): n for n in ucm["actors"].values()}
    cases = {n.split()[0] for n in ucm["cases"].values() if re.match(r"UC\d+", n)}
    req_ids = {r["id"] for r in req["system_requirements"]}
    stories = parse_stories(text)
    seen = Counter(s["text"].lower() for s in stories)
    for st in stories:
        sid = st["id"]

        def bad(code, t):
            issues.append((sid, code, t))
            stats[code] += 1
        m = re.match(r"^As (?:a|an)\s+(.+?),\s+I want\s+(.+?)(?:,\s+so that\s+((?:(?!,\s+so that\s).)+?))?\.?$", st["text"])
        if not m:
            bad("StoryR1", f"not in the form \"As a <role>, I want <action>, so that <goal>\": \"{st['text'][:60]}\"")
        else:
            role, means, ends = m.groups()
            if not ends:
                bad("StoryR1", "no \"so that <goal>\" part — the purpose is unclear")
            if role.lower() not in actors:
                bad("StoryR2", f"role \"{role}\" is not an actor of the use case model")
            if NONSINGULAR.search(means.lower()):
                bad("StoryR3", f"not atomic: \"{NONSINGULAR.search(means.lower()).group(0)}\"")
            for cat, rx in VAGUE.items():
                f = re.findall(r"(?<![\w])(?:" + rx + r")", st["text"].lower())
                if f:
                    bad("StoryR4", f"{cat}: \"{', '.join(dict.fromkeys(f))}\"")
        ucs = re.findall(r"UC\d+", st["meta"])
        reqs = re.findall(r"SR-\d+", st["meta"])
        if not ucs or not reqs:
            bad("StoryR5", "no link with a use case or requirements")
        for u in ucs:
            if u not in cases:
                bad("StoryR5", f"use case {u} is not in the model")
        for r in reqs:
            if r not in req_ids:
                bad("StoryR5", f"requirement {r} does not exist")
        if not st["sc"]:
            bad("StoryR6", "no acceptance criteria")
        for sc in st["sc"]:
            if not any(states_in(x) for x in sc["steps"]):
                runs.append((sid, sc["name"], "behavior outside the state machine — checked by code tests", "—", None))
                continue
            given = [s for x in sc["steps"] if x.startswith("Given") for s in states_in(x)]
            if not given and any(x.startswith("Given") and "new order" in x for x in sc["steps"]):
                given = ["[*]"]
            when = [s for x in sc["steps"] if x.startswith("When") for s in states_in(x)]
            then_state = [s for x in sc["steps"] if x.startswith("Then") for s in states_in(x)]
            then_act = [s for x in sc["steps"] if x.startswith("And the action") for s in states_in(x)]
            unknown = [g for g in given + then_state if g not in sm.states and g != "[*]"] + \
                      [w for w in when if w not in sm.events and not w.startswith("after(")] + \
                      [a for a in then_act if a not in sm.actions]
            if unknown:
                bad("StoryR7", f"\"{sc['name']}\": unknown in the state machine: {', '.join(unknown)}")
                continue
            if not given or not when or not then_state:
                bad("StoryR7", f"\"{sc['name']}\": Given / When / Then missing")
                continue
            end, acts, log, rej = sm.run(given[0], when)
            ok = end == then_state[0] and all(a in acts for a in then_act)
            runs.append((sid, sc["name"], " → ".join(log), end, ok))
            if not ok:
                bad("StoryR8", f"\"{sc['name']}\": expected \"{then_state[0]}\""
                           + (f" and actions {then_act}" if then_act else "") + f", the state machine gave \"{end}\""
                           + (f", actions {acts}" if then_act else ""))
        if seen[st["text"].lower()] > 1:
            bad("StoryR9", "the story is duplicated")
    return stories, issues, stats, runs


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    summary, env = None, {}
    while "--var" in args:
        i = args.index("--var")
        k, _, v = args[i + 1].partition("=")
        env[k] = v
        del args[i:i + 2]
    if "--summary" in args:
        i = args.index("--summary")
        summary = args[i + 1]
        del args[i:i + 2]
    kind, path, req_path, sm_path, *uc_files = args
    req = json.loads(Path(req_path).read_text(encoding="utf-8"))
    sm = Automaton(sm_path, env)
    ucm = parse_uc(uc_files)
    text = Path(path).read_text(encoding="utf-8")
    if kind == "uc":
        items, issues, stats, runs = check_uc(args, text, req, sm, ucm)
        print(f"Use case specifications: {len(items)}; main scenario steps "
              f"{sum(len(s['steps']) for s in items)}; extensions {sum(len(s['ext']) for s in items)}")
        codes = [f"SpR{k}" for k in range(1, 9)]
    else:
        items, issues, stats, runs = check_stories(args, text, req, sm, ucm)
        print(f"Stories: {len(items)}; acceptance criteria {sum(len(s['sc']) for s in items)}")
        codes = [f"StoryR{k}" for k in range(1, 10)]
    for code in codes:
        rows = [(i, t) for i, c, t in issues if c == code]
        print(f"[{'yes' if not rows else 'NO '}] {code}: findings {len(rows)}")
        for i, t in rows:
            print(f"      {i}: {t}")
    auto = [r for r in runs if r[4] is not None]
    print(f"Execution on the state machine ({Path(sm_path).name}): scenarios {len(auto)}, "
          f"successful {sum(1 for r in auto if r[4])}; outside the state machine {len(runs) - len(auto)}")
    for i, name, log, end, ok in runs:
        mark = "—  " if ok is None else ("yes" if ok else "NO ")
        print(f"   [{mark}] {i} {name}: {log}")
    print(f"Summary: findings {sum(stats.values())}")
    if summary:
        Path(summary).write_text(json.dumps({"items": len(items), "defects": dict(stats),
                                             "scenarios": len(auto), "successful": sum(1 for r in auto if r[4])},
                                            ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()

"""Перевірка специфікацій прецедентів і користувацьких історій з виконанням сценаріїв на автоматі станів (підрозділ 4.3).

  python tools/spec_check.py uc      <специфікації.md>  <requirements.json> <автомат.puml> <діаграма.puml>... [--summary f]
  python tools/spec_check.py stories <історії.feature>  <requirements.json> <автомат.puml> <діаграма.puml>... [--summary f]
  [--var ім'я=значення ...] — значення для сторожових умов автомата виду «x = v», «x <> v» (підрозділ 5.4)

Специфікації прецедентів (шаблон А. Кокберна, розмітка розділу 4.3): обов'язкові розділи; відповідність моделі
прецедентів (UseCase, основний актор); форма кроків; умови поза основним сценарієм; кількість кроків; розширення
(посилання на крок, завершення); трасування до вимог ([СВ-NN]) і повнота покриття вимог прецедента;
виконуваність основного сценарію і розширень на автоматі станів (події у {фігурних дужках}).
Історії: шаблон «Як <роль>, я хочу <дія>, щоб <мета>»; роль — актор; атомарність; нечіткі терміни; зв'язок з
прецедентом і вимогами; критерії приймання Gherkin (Дано / Коли / Тоді / І), які виконуються на автоматі.
Коди дефектів ДС1–ДС8 (специфікації) і ДІ1–ДІ9 (історії) — табл. 4.35.
"""
import json
import re
import sys
from collections import Counter, deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from sm_exec import load as load_sm  # noqa: E402
from uc_check_uk import parse as parse_uc  # noqa: E402
from req_check_uk import VAGUE, NONSINGULAR  # noqa: E402

UI = re.compile(r"\b(?:натиска\w*|кнопк\w*|екран\w*|вводить|клацає|меню|форм[уаиі])\b|баз[іуа] даних", re.I)
SECTIONS = ["Рівень", "Основний актор", "Зацікавлені сторони та інтереси", "Передумови", "Мінімальні гарантії",
            "Гарантії успіху", "Тригер", "Основний сценарій", "Розширення"]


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
        """Сторожова умова виду «x = v» або «x <> v» за значеннями --var; без умови — завжди істина."""
        g = t.get("guard", "")
        if not g:
            return True
        m = re.fullmatch(r"\s*(\S+)\s*(=|<>)\s*(\S+)\s*", g)
        if not m or m.group(1) not in self.env:
            return False
        return (self.env[m.group(1)] == m.group(3)) == (m.group(2) == "=")

    def path_to(self, target):
        """Найкоротша послідовність подій від початкового стану до цільового."""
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
        """Виконує події; повертає (стан, дії, журнал, відкинуті)."""
        acts, log, rejected, deferred = [], [], [], []

        def dispatch(s, ev):
            tr = next((t for t in self.trans if t["src"] == s and t["trigger"] == ev and self.enabled(t)), None)
            if tr is None:
                if self.behav.get(s, {}).get("defer") == ev:
                    deferred.append(ev)
                    log.append(f"{ev}: відкладено в «{s}»")
                    return s
                rejected.append((s, ev))
                log.append(f"{ev}: ВІДКИНУТО в «{s}»")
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
    return re.findall(r"«([^»]+)»", text)


def parse_specs(text):
    specs = []
    for block in re.split(r"^# ", text, flags=re.M)[1:]:
        lines = block.splitlines()
        m = re.match(r"(UC\d+)\s+(.*)", lines[0])
        sp = {"id": m.group(1), "name": m.group(2).strip(), "sec": {}, "steps": [], "ext": []}
        cur = None
        for ln in lines[1:]:
            h = re.match(r"^([А-ЯІЇЄҐ][^:]{2,40}):\s*(.*)$", ln)
            if h and h.group(1) in SECTIONS + ["Вимоги"]:
                cur = h.group(1)
                sp["sec"][cur] = h.group(2).strip()
                continue
            if cur == "Основний сценарій" and (s := re.match(r"^(\d+)\.\s+(.*)", ln)):
                sp["steps"].append((int(s.group(1)), s.group(2)))
            elif cur == "Розширення":
                e = re.match(r"^(\*|\d+)([а-я])\.\s+(.*)", ln)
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
    req_ids = {r["id"] for r in req["системні_вимоги"]}
    by_uc = {}
    for r in req["системні_вимоги"]:
        for t in r.get("трасування", []):
            if t.startswith("uc:"):
                by_uc.setdefault(t[3:], set()).add(r["id"])
    specs = parse_specs(spec_text)
    runs = []
    for sp in specs:
        uid = sp["id"]

        def bad(code, text):
            issues.append((uid, code, text))
            stats[code] += 1
        miss = [s for s in SECTIONS if not sp["sec"].get(s) and not (s == "Основний сценарій" and sp["steps"])
                and not (s == "Розширення" and sp["ext"])]
        if miss:
            bad("ДС1", "бракує розділів: " + ", ".join(miss))
        actor = sp["sec"].get("Основний актор", "").split(" (")[0].strip()
        if uid not in cases:
            bad("ДС2", f"прецедента {uid} немає в моделі прецедентів")
        elif actor:
            alias = next((a for a, n in ucm["actors"].items() if n == actor), None)
            me = cases[uid][0]
            bases = [b for b, a in ucm["incl"] if a == me]
            if actor not in actors:
                bad("ДС2", f"основний актор «{actor}» не є актором моделі прецедентів")
            elif (alias, me) not in assoc and not any((alias, b) in assoc for b in bases):
                bad("ДС2", f"актор «{actor}» не пов'язаний з {uid} ні прямо, ні через include")
        subjects = actors | {"Система"}
        for n, st in sp["steps"]:
            first = st.split()[0]
            if not any(st.startswith(s) for s in subjects):
                bad("ДС3", f"крок {n}: не починається з актора чи «Система»: «{st[:50]}…»")
            if UI.search(st):
                bad("ДС3", f"крок {n}: крок інтерфейсу чи технічна дія: «{st[:50]}…»")
            if re.search(r"\bякщо\b", st.lower()):
                bad("ДС4", f"крок {n}: умова в основному сценарії — її місце в розширеннях")
            del first
        if not 3 <= len(sp["steps"]) <= 9:
            bad("ДС5", f"основний сценарій має {len(sp['steps'])} кроків (рекомендовано 3–9)")
        nums = {n for n, _ in sp["steps"]}
        for e in sp["ext"]:
            if e["at"] != "*" and int(e["at"]) not in nums:
                bad("ДС6", f"розширення {e['label']} посилається на неіснуючий крок {e['at']}")
            last = e["steps"][-1] if e["steps"] else ""
            g = re.search(r"повертається до кроку (\d+)", last)
            if not (g or re.search(r"завершується (успіхом|невдачею)", last)):
                bad("ДС6", f"розширення {e['label']}: немає завершення (повернення до кроку або результату)")
            elif g and int(g.group(1)) not in nums:
                bad("ДС6", f"розширення {e['label']}: повернення до неіснуючого кроку {g.group(1)}")
        mentioned = set(re.findall(r"СВ-\d+", spec_text.split("# " + uid, 1)[1].split("\n# ", 1)[0]))
        for r in sorted(mentioned - req_ids):
            bad("ДС7", f"посилання на неіснуючу вимогу {r}")
        for r in sorted(by_uc.get(uid, set()) - mentioned, key=lambda x: int(x[3:])):
            bad("ДС7", f"вимога {r} посилається на {uid}, але в специфікації не згадана")
        # ДС8: виконання на автоматі
        pre = states_in(sp["sec"].get("Передумови", ""))
        start = pre[0] if pre else sm.init
        if start not in sm.states:
            bad("ДС8", f"стан передумови «{start}» відсутній в автоматі")
            continue
        main_ev = [(n, ev) for n, st in sp["steps"] for ev in events_of(st)]
        for _, ev in main_ev:
            if ev not in sm.events and not ev.startswith("after("):
                bad("ДС8", f"подія {{{ev}}} відсутня в автоматі")
        goal = [s for s in states_in(sp["sec"].get("Гарантії успіху", "")) if s in sm.states]
        end, acts, log, rej = sm.run(start, [ev for _, ev in main_ev])
        ok = not rej and (not goal or end == goal[0])
        runs.append((uid, "основний", " → ".join(log) or "(подій немає)", end, ok))
        if rej:
            bad("ДС8", f"основний сценарій: подію відкинуто ({', '.join(f'{e} у «{s}»' for s, e in rej)})")
        if goal and end != goal[0]:
            bad("ДС8", f"основний сценарій завершується в «{end}», а гарантія успіху — «{goal[0]}»")
        mg = [s for s in states_in(sp["sec"].get("Мінімальні гарантії", "")) if s in sm.states]
        for e in sp["ext"]:
            k = int(e["at"]) if e["at"] != "*" else 1
            prefix = [ev for n, ev in main_ev if n < k]
            ext_ev = events_of(e["cond"]) + [ev for st in e["steps"] for ev in events_of(st)]
            last = e["steps"][-1] if e["steps"] else ""
            g = re.search(r"повертається до кроку (\d+)", last)
            tail = [ev for n, ev in main_ev if g and n >= int(g.group(1))]
            end, acts, log, rej = sm.run(start, prefix + ext_ev + tail)
            explicit = [s for s in states_in(last) if s in sm.states]
            if explicit:
                exp = explicit[0]
            elif "успіхом" in last or g:
                exp = goal[0] if goal else None
            else:
                exp = mg[0] if mg else None
            ok = not rej and (exp is None or end == exp)
            runs.append((uid, e["label"], " → ".join(log) or "(подій немає)", end, ok))
            if rej:
                bad("ДС8", f"розширення {e['label']}: подію відкинуто "
                           f"({', '.join(f'{x} у «{s}»' for s, x in rej)})")
            if exp and end != exp:
                bad("ДС8", f"розширення {e['label']} завершується в «{end}», очікувано «{exp}»")
    return specs, issues, stats, runs


def parse_stories(text):
    stories = []
    for block in re.split(r"^Функціонал:\s*", text, flags=re.M)[1:]:
        lines = block.splitlines()
        m = re.match(r"(US-\d+)\s+(.*)", lines[0])
        st = {"id": m.group(1), "title": m.group(2), "text": "", "meta": "", "sc": []}
        for ln in lines[1:]:
            s = ln.strip()
            if s.startswith("Як "):
                st["text"] = s
            elif s.startswith("Прецедент:"):
                st["meta"] = s
            elif s.startswith("Сценарій:"):
                st["sc"].append({"name": s[9:].strip(), "steps": []})
            elif st["sc"] and re.match(r"^(Дано|Коли|Тоді|І)\b", s):
                st["sc"][-1]["steps"].append(s)
        stories.append(st)
    return stories


def check_stories(args, text, req, sm, ucm):
    issues, stats, runs = [], Counter(), []
    actors = {n.lower(): n for n in ucm["actors"].values()}
    cases = {n.split()[0] for n in ucm["cases"].values() if re.match(r"UC\d+", n)}
    req_ids = {r["id"] for r in req["системні_вимоги"]}
    stories = parse_stories(text)
    seen = Counter(s["text"].lower() for s in stories)
    for st in stories:
        sid = st["id"]

        def bad(code, t):
            issues.append((sid, code, t))
            stats[code] += 1
        m = re.match(r"^Як\s+(.+?),\s+я хочу,?\s+(.+?)(?:,\s+щоб\s+((?:(?!,\s+щоб\s).)+?))?\.?$", st["text"])
        if not m:
            bad("ДІ1", f"не за шаблоном «Як <роль>, я хочу <дія>, щоб <мета>»: «{st['text'][:60]}»")
        else:
            role, means, ends = m.groups()
            if not ends:
                bad("ДІ1", "немає частини «щоб <мета>» — незрозуміло, навіщо")
            if role.lower() not in actors:
                bad("ДІ2", f"роль «{role}» не є актором моделі прецедентів")
            if NONSINGULAR.search(means.lower()):
                bad("ДІ3", f"неатомарна: «{NONSINGULAR.search(means.lower()).group(0)}»")
            for cat, rx in VAGUE.items():
                f = re.findall(r"(?<![\w])(?:" + rx + r")", st["text"].lower())
                if f:
                    bad("ДІ4", f"{cat}: «{', '.join(dict.fromkeys(f))}»")
        ucs = re.findall(r"UC\d+", st["meta"])
        reqs = re.findall(r"СВ-\d+", st["meta"])
        if not ucs or not reqs:
            bad("ДІ5", "немає зв'язку з прецедентом або вимогами")
        for u in ucs:
            if u not in cases:
                bad("ДІ5", f"прецедента {u} немає в моделі")
        for r in reqs:
            if r not in req_ids:
                bad("ДІ5", f"вимоги {r} не існує")
        if not st["sc"]:
            bad("ДІ6", "немає критеріїв приймання")
        for sc in st["sc"]:
            if not any(states_in(x) for x in sc["steps"]):
                runs.append((sid, sc["name"], "поведінка поза автоматом — перевіряється тестами коду", "—", None))
                continue
            given = [s for x in sc["steps"] if x.startswith("Дано") for s in states_in(x)]
            if not given and any(x.startswith("Дано") and "нове замовлення" in x for x in sc["steps"]):
                given = ["[*]"]
            when = [s for x in sc["steps"] if x.startswith("Коли") for s in states_in(x)]
            then_state = [s for x in sc["steps"] if x.startswith("Тоді") for s in states_in(x)]
            then_act = [s for x in sc["steps"] if x.startswith("І виконано") for s in states_in(x)]
            unknown = [g for g in given + then_state if g not in sm.states and g != "[*]"] + \
                      [w for w in when if w not in sm.events and not w.startswith("after(")] + \
                      [a for a in then_act if a not in sm.actions]
            if unknown:
                bad("ДІ7", f"«{sc['name']}»: невідомі в автоматі: {', '.join(unknown)}")
                continue
            if not given or not when or not then_state:
                bad("ДІ7", f"«{sc['name']}»: бракує Дано / Коли / Тоді")
                continue
            end, acts, log, rej = sm.run(given[0], when)
            ok = end == then_state[0] and all(a in acts for a in then_act)
            runs.append((sid, sc["name"], " → ".join(log), end, ok))
            if not ok:
                bad("ДІ8", f"«{sc['name']}»: очікувано «{then_state[0]}»"
                           + (f" і дії {then_act}" if then_act else "") + f", автомат дав «{end}»"
                           + (f", дії {acts}" if then_act else ""))
        if seen[st["text"].lower()] > 1:
            bad("ДІ9", "історія повторюється")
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
        print(f"Специфікацій прецедентів: {len(items)}; кроків основних сценаріїв "
              f"{sum(len(s['steps']) for s in items)}; розширень {sum(len(s['ext']) for s in items)}")
        codes = [f"ДС{k}" for k in range(1, 9)]
    else:
        items, issues, stats, runs = check_stories(args, text, req, sm, ucm)
        print(f"Історій: {len(items)}; критеріїв приймання {sum(len(s['sc']) for s in items)}")
        codes = [f"ДІ{k}" for k in range(1, 10)]
    for code in codes:
        rows = [(i, t) for i, c, t in issues if c == code]
        print(f"[{'так' if not rows else 'НІ '}] {code}: зауважень {len(rows)}")
        for i, t in rows:
            print(f"      {i}: {t}")
    auto = [r for r in runs if r[4] is not None]
    print(f"Виконання на автоматі станів ({Path(sm_path).name}): сценаріїв {len(auto)}, "
          f"успішних {sum(1 for r in auto if r[4])}; поза автоматом {len(runs) - len(auto)}")
    for i, name, log, end, ok in runs:
        mark = "—  " if ok is None else ("так" if ok else "НІ ")
        print(f"   [{mark}] {i} {name}: {log}")
    print(f"Підсумок: зауважень {sum(stats.values())}")
    if summary:
        Path(summary).write_text(json.dumps({"елементів": len(items), "дефекти": dict(stats),
                                             "сценаріїв": len(auto), "успішних": sum(1 for r in auto if r[4])},
                                            ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()

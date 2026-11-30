"""Інтерпретатор автоматів станів UML з PlantUML за спрощеною семантикою PSSM (підрозділ 3.3).

  python tools/sm_exec.py <автомат.puml> [--timing <out.puml>]

Реалізовано (плоский автомат без ієрархії й ортогональних регіонів):
  * пул подій (FIFO) і кроки «виконання до завершення» (run-to-completion, RTC): за крок обробляється одна подія;
  * події завершення стану мають пріоритет над іншими подіями пулу;
  * порядок кроку переходу: exit джерела (з перериванням doActivity) → effect → entry цілі (запуск doActivity);
  * події часу after(N хв): плануються при вході в стан, скасовуються при виході;
  * doActivity триває задану кількість хвилин; після завершення породжує подію завершення стану;
  * подія без придатного переходу відкидається (відкладені події не реалізовано);
  * перехід у кінцевий стан завершує автомат.
Сценарії — список (час, подія) зовнішніх подій; модельний час дискретний, у хвилинах.
"""
import heapq
import re
import sys
from pathlib import Path

DO_DURATION = {"приготування": 20}          # бібліотека поведінок: тривалість doActivity, хв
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
        self.pool = []          # (час, пріоритет, порядок, подія)
        self.timers = {}        # подія часу -> квиток
        self.do = None          # (назва, час завершення, квиток)
        self.timeline = []      # (час, стан) для часової діаграми
        self.do_line = []       # (час, стан doActivity)
        self.deferred = []      # відкладені події

    def put(self, t, event, prio=1):
        self.seq += 1
        heapq.heappush(self.pool, (t, prio, self.seq, event))
        return self.seq

    def enter(self, t, s):
        self.state = s
        self.timeline.append((t, s))
        if self.deferred and self.behav.get(s, {}).get("defer") not in self.deferred:
            for ev in self.deferred:
                self.log(t, f"відкладену подію «{ev}» повернуто до пулу")
                self.put(t, ev, prio=1)
            self.deferred = []
        if s == "[*]":
            self.done = True
            self.log(t, "автомат завершено (кінцевий стан)")
            return
        b = self.behav.get(s, {})
        if "entry" in b:
            self.log(t, f"entry {s} / {b['entry']}")
        if "do" in b:
            dur = DO_DURATION.get(b["do"], 0)
            tk = self.put(t + dur, f"⟨завершення do {b['do']}⟩", prio=0)
            self.do = (b["do"], t + dur, tk)
            self.do_line.append((t, "виконується"))
            self.log(t, f"старт doActivity {b['do']} (триватиме {dur} хв)")
        for tr in self.trans:
            m = re.match(r"after\((\d+)", tr["trigger"])
            if tr["src"] == s and m:
                self.timers[tr["trigger"]] = self.put(t + int(m.group(1)), tr["trigger"], prio=1)
        if "do" not in b and any(tr["src"] == s and tr["trigger"] == "" for tr in self.trans):
            self.put(t, f"⟨завершення стану {s}⟩", prio=0)   # події завершення — з пріоритетом

    def exit(self, t, s):
        if self.do:
            name, end, tk = self.do
            self.pool = [e for e in self.pool if e[2] != tk]
            heapq.heapify(self.pool)
            if end > t:
                self.log(t, f"doActivity {name} ПЕРЕРВАНО при виході зі стану {s}")
                self.do_line.append((t, "перервано"))
            self.do = None
        for trig, tk in list(self.timers.items()):
            self.pool = [e for e in self.pool if e[2] != tk]
            heapq.heapify(self.pool)
            self.log(t, f"подію часу {trig} скасовано")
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
            self.log(t, f"подію «{ev}» відкинуто: автомат завершено")
            return
        if ev.startswith("⟨завершення"):
            if ev.startswith("⟨завершення do"):
                name = self.do[0] if self.do else "?"
                self.do = None
                self.do_line.append((t, "завершено"))
                self.log(t, f"doActivity {name} завершено → подія завершення стану {self.state}")
            cand = [tr for tr in self.trans if tr["src"] == self.state and tr["trigger"] == ""]
            if not cand:
                self.log(t, f"   переходу за подією завершення зі стану {self.state} немає — подію відкинуто")
                return
            self.log(t, f"RTC-крок: подія завершення стану {self.state} → {cand[0]['dst']}")
            self.fire(t, cand[0])
            return
        if ev.startswith("after("):
            self.timers.pop(ev, None)
        cand = [tr for tr in self.trans if tr["src"] == self.state and tr["trigger"] == ev]
        if not cand:
            if self.behav.get(self.state, {}).get("defer") == ev:
                self.deferred.append(ev)
                self.log(t, f"подія «{ev}» у стані {self.state}: ВІДКЛАДЕНО (defer)")
                return
            self.log(t, f"подія «{ev}» у стані {self.state}: придатного переходу немає — ВІДКИНУТО")
            return
        self.log(t, f"RTC-крок: подія «{ev}»: {self.state} → {cand[0]['dst']}")
        self.fire(t, cand[0])

    def run(self, external):
        init = next(tr for tr in self.trans if tr["src"] == "[*]")
        self.log(0, f"початковий крок: [*] → {init['dst']} ({init['trigger']})")
        self.enter(0, init["dst"])
        for item in external:
            t, ev = item[0], item[1]
            self.put(t, ev, prio=item[2] if len(item) > 2 else 2)   # за замовчуванням — після подій часу
        while self.pool:
            self.step()


COVER = set()

SCENARIOS = {
    "С1 успішна доставка": [(5, "платіжПідтверджено"), (7, "продавецьПрийняв"), (30, "курʼєрЗабрав"),
                            (55, "підтвердитиДоставку")],
    "С2 тайм-аут оплати": [],
    "С3 скасування під час приготування": [(5, "платіжПідтверджено"), (6, "продавецьПрийняв"), (10, "скасувати")],
    "С4 подія без переходу": [(5, "платіжПідтверджено"), (6, "продавецьПрийняв"), (20, "курʼєрЗабрав"),
                              (25, "скасувати"), (40, "підтвердитиДоставку")],
    "С6 курʼєр раніше за готовність": [(5, "платіжПідтверджено"), (6, "продавецьПрийняв"), (20, "курʼєрЗабрав"),
                                     (40, "підтвердитиДоставку")],
    "С5а оплата в момент тайм-ауту, подія часу першою": [(15, "платіжПідтверджено")],
    "С5б оплата в момент тайм-ауту, оплата першою": [(15, "платіжПідтверджено", 0)],
}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    trans, behav = load(sys.argv[1])
    print(f"Автомат: {Path(sys.argv[1]).name}; переходів {len(trans)}; станів з поведінкою {len(behav)}")
    keep = {}
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None
    for name, ext in SCENARIOS.items():
        if only and name.split()[0] not in only:
            continue
        print(f"== {name}")
        m = Machine(trans, behav, lambda t, s: print(f"   t={t:>2} хв  {s}"))
        m.run(ext)
        print(f"   підсумок: " + (f"автомат завершено зі стану {m.timeline[-2][1]}" if m.done
                                     else f"автомат залишився у стані {m.state}"))
        keep[name] = m
    if "--coverage" in sys.argv:
        states = sorted({tr["src"] for tr in trans if tr["src"] != "[*]"} | {tr["dst"] for tr in trans if tr["dst"] != "[*]"})
        events = sorted({tr["trigger"] for tr in trans if tr["trigger"] and tr["src"] != "[*]"})
        live = [s for s in states if any(tr["src"] == s and tr["dst"] != "[*]" for tr in trans)]
        total = [(s, e) for s in live for e in events]
        fired = [(s, e) for s, e in total if any(tr["src"] == s and tr["trigger"] == e for tr in trans)]
        cov = [x for x in total if x in COVER]
        print(f"Покриття пар «стан × подія» (стани з вихідними переходами: {len(live)}, події: {len(events)}):")
        print(f"   усього пар {len(total)}; з них з переходом {len(fired)}, без переходу {len(total) - len(fired)}")
        print(f"   покрито сценаріями: {len(cov)} з {len(total)} "
              f"(з переходом {len([x for x in cov if x in fired])} з {len(fired)}, "
              f"без переходу {len([x for x in cov if x not in fired])} з {len(total) - len(fired)})")
    if "--matrix" in sys.argv:
        from collections import deque
        init = next(tr["dst"] for tr in trans if tr["src"] == "[*]")
        paths, q = {init: []}, deque([init])
        while q:                                   # найкоротші шляхи до станів зовнішніми подіями
            s = q.popleft()
            for tr in trans:
                if tr["src"] == s and not tr["trigger"].startswith("after") \
                        and tr["dst"] not in paths and tr["dst"] != "[*]":
                    paths[tr["dst"]] = paths[s] + [tr["trigger"]]
                    q.append(tr["dst"])
        events = sorted({tr["trigger"] for tr in trans if tr["trigger"] and tr["src"] != "[*]"})
        live = [s for s in paths if any(tr["src"] == s and tr["dst"] != "[*]" for tr in trans)]
        print("Матриця «стан × подія» (автоматичні сценарії: шлях до стану, потім подія):")
        print(f"   {'стан':<16}" + "".join(f"{e[:11]:<13}" for e in events))
        stats = {"перехід": 0, "відкинуто": 0, "відкладено": 0}
        for s in live:
            row = []
            for e in events:
                log = []
                m = Machine(trans, behav, lambda tt, msg: log.append(msg))
                ext, k = [], 0
                for ev in paths[s]:                    # "" — перехід за подією завершення: чекати 30 хв
                    k += 30 if ev == "" else 1
                    if ev:
                        ext.append((k, ev))
                k += 30 if paths[s] and paths[s][-1] == "" else 1
                ext.append((k, e))
                if e.startswith("after("):
                    ext = ext[:-1]                     # подія часу настає сама
                m.run(ext)
                last = [x for x in log if f"«{e}»" in x]
                if any("ВІДКИНУТО" in x for x in last) or (e.startswith("after(") and not any("RTC-крок" in x and e in x for x in log)):
                    row.append("—"); stats["відкинуто"] += 1
                elif any("ВІДКЛАДЕНО" in x for x in last):
                    row.append("відкл."); stats["відкладено"] += 1
                else:
                    tgt = next((x.split("→ ")[-1] for x in log if "RTC-крок" in x and f"«{e}»" in x), "?")
                    row.append(tgt[:11]); stats["перехід"] += 1
            print(f"   {s:<16}" + "".join(f"{c:<13}" for c in row))
        print(f"   комбінацій {len(live) * len(events)}: перехід {stats['перехід']}, "
              f"відкинуто {stats['відкинуто']}, відкладено {stats['відкладено']}")
    if "--timing" in sys.argv:
        m = keep["С3 скасування під час приготування"]
        out = ["@startuml fig_timing", "skinparam monochrome true", "skinparam defaultFontName \"Arial\"",
               "concise \"Замовлення\" as З", "concise \"doActivity приготування\" as D", "scale 2 as 30 pixels"]
        events = sorted(set([t for t, _ in m.timeline] + [t for t, _ in m.do_line]))
        for t in events:
            out.append(f"@{t}")
            for tt, s in m.timeline:
                if tt == t:
                    if s != "[*]":
                        out.append(f"З is {s}")
            for tt, s in m.do_line:
                if tt == t:
                    out.append(f"D is {s}")
        if not any(t == 0 for t, _ in m.do_line):
            out.insert(out.index("@0") + 1, "D is {-}")
        out += ["@26", "D is {-}", "@enduml"]
        Path(sys.argv[sys.argv.index("--timing") + 1]).write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

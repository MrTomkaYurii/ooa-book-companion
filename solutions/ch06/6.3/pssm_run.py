"""Виправлений вибір переходів для tools/hsm.py (завдання 6.3-6). Книжковий інструмент не змінено.

Два правила PSSM 1.0, яких бракує в hsm.Run.enabled:
  1. серед конфліктних переходів перемагає той, чиє джерело вкладене глибше (а не той, чий активний
     листовий стан іде раніше за алфавітом);
  2. подія відкладається, якщо якийсь активний стан її відкладає і немає переходу з вищим пріоритетом,
     тобто з джерелом у самому цьому стані або в його підстані. Перехід в ортогональному регіоні
     відкладення не скасовує.
"""
import hsm_uk as hsm


class PssmRun(hsm.Run):
    def enabled(self, event):
        chosen, deferring = [], set()
        for leaf in sorted(s for s in self.active if not self.m.states[s].composite):
            for state in [leaf] + self.m.ancestors(leaf):
                cand = [t for t in self.m.trans
                        if t.src.split("[")[0] == state and t.event == event and self.guard_ok(t)]
                if cand:
                    if len(cand) > 1:
                        self.nondet.append((self.now, event, state, [c.line for c in cand]))
                    if cand[0] not in chosen:
                        chosen.append(cand[0])
                    break
                if event in self.m.states[state].defer:
                    deferring.add(state)
                    break
        for state in deferring:
            if not any(self.m.is_desc(t.src.split("[")[0], state) for t in chosen):
                return [], True
        final = []
        for t in sorted(chosen, key=lambda t: -len(self.m.ancestors(t.src.split("[")[0]))):
            src = t.src.split("[")[0]
            if not any(self.m.is_desc(src, f.src.split("[")[0]) or self.m.is_desc(f.src.split("[")[0], src)
                       for f in final):
                final.append(t)
        # порядок виконання — за порядком регіонів у моделі, а не за глибиною
        return [t for t in chosen if t in final], False

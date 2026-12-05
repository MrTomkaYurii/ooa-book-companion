"""Corrected transition selection for tools/hsm.py (exercise 6.3-6). The book's tool is not changed.

Two PSSM 1.0 rules missing from hsm.Run.enabled:
  1. among conflicting transitions the one whose source is nested deeper wins (not the one whose active
     leaf state comes first alphabetically);
  2. an event is deferred if some active state defers it and there is no transition with a higher priority,
     that is, with its source in that very state or in its substate. A transition in an orthogonal region
     does not cancel the deferral.
"""
import hsm as hsm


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
        # execution order follows the order of regions in the model, not the depth
        return [t for t in chosen if t in final], False

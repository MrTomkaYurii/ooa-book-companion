"""Section 6.4. Second-order mutants of state machine v6: does one defect mask another?

  python -I chapters/ch06/code/p64/higher_order.py
Pairs of operators of mutate_behavior.SM are applied one after the other; a mutant is detected if the findings of
hsm.py check or the set of scenarios that diverge from v5 change (as in mutate_behavior.py).
"""
import sys
import tempfile
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mutate_behavior as mb  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    src = (mb.P63 / "order_states_v6.puml").read_text(encoding="utf-8")
    base, dk = mb.hsm_oracle(mb.P63 / "order_states_v6.puml")
    ops = {m[0]: m for m in mb.SM}
    single = {}
    tmp = Path(tempfile.mkdtemp(prefix="p64ho_"))
    for mid, (_, cat, desc, f) in ops.items():
        p = tmp / f"{mid}.puml"
        p.write_text(f(src), encoding="utf-8")
        c, _ = mb.hsm_oracle(p)
        single[mid] = c
    rows = []
    for a, b in combinations(sorted(ops, key=lambda x: int(x[1:])), 2):
        t = ops[b][3](ops[a][3](src))
        if t == ops[a][3](src) or t == ops[b][3](src):
            continue                       # the operators conflict (the second was not applied)
        p = tmp / f"{a}_{b}.puml"
        p.write_text(t, encoding="utf-8")
        c, _ = mb.hsm_oracle(p)
        how, ch = mb.detect(base, c, dk)
        sa = mb.detect(base, single[a], dk)[0] != "NO"
        sb = mb.detect(base, single[b], dk)[0] != "NO"
        rows.append((a, b, sa, sb, how, c.get("divergences", ""), c))
    n = len(rows)
    det = sum(r[4] != "NO" for r in rows)
    both_alive = [r for r in rows if not r[2] and not r[3]]
    lost = [r for r in rows if (r[2] or r[3]) and r[4] == "NO"]
    print(f"Second-order mutants (pairs of the 10 state machine operators): {n}; detected {det}")
    print(f"Pairs where at least one first-order mutant is detected but the pair is not (masking): {len(lost)}")
    for r in lost:
        print("  masking:", r[0], "+", r[1])
    print(f"Pairs of two undetected first-order mutants: {len(both_alive)}")
    # pairs detected but more weakly (fewer divergence scenarios than for each mutant alone)
    weaker = []
    for a, b, sa, sb, how, dif, c in rows:
        da = set(filter(None, single[a].get("divergences", "").split(",")))
        db = set(filter(None, single[b].get("divergences", "").split(",")))
        dd = set(filter(None, dif.split(",")))
        bd = set(filter(None, base.get("divergences", "").split(",")))
        if (da ^ bd or db ^ bd) and not (dd ^ bd) and how != "NO":
            weaker.append((a, b))
    print(f"Pairs detected only statically although single mutants gave execution divergences: {len(weaker)}")
    for a, b in weaker:
        print("  partial masking of execution:", a, "+", b)


if __name__ == "__main__":
    main()

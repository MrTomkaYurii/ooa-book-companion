"""Підрозділ 6.4. Мутанти другого порядку для автомата v6: чи маскує одна вада іншу.

  python -I chapters/ch06/code/p64/higher_order.py
Пари операторів з mutate_behavior.SM застосовуються послідовно; мутант виявлено, якщо змінилися
зауваження hsm.py check або множина сценаріїв, що розходяться з v5 (як у mutate_behavior.py).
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
            continue                       # оператори конфліктують (другий не застосувався)
        p = tmp / f"{a}_{b}.puml"
        p.write_text(t, encoding="utf-8")
        c, _ = mb.hsm_oracle(p)
        how, ch = mb.detect(base, c, dk)
        sa = mb.detect(base, single[a], dk)[0] != "НІ"
        sb = mb.detect(base, single[b], dk)[0] != "НІ"
        masked = how != "НІ" and False
        rows.append((a, b, sa, sb, how, c.get("розбіжності", ""), c))
    n = len(rows)
    det = sum(r[4] != "НІ" for r in rows)
    both_alive = [r for r in rows if not r[2] and not r[3]]
    lost = [r for r in rows if (r[2] or r[3]) and r[4] == "НІ"]
    print(f"Мутантів другого порядку (пари з 10 операторів автомата): {n}; виявлено {det}")
    print(f"Пари, де хоча б один мутант першого порядку виявлено, але пару — ні (маскування): {len(lost)}")
    for r in lost:
        print("  маскування:", r[0], "+", r[1])
    print(f"Пари з двох невиявлених мутантів першого порядку: {len(both_alive)}")
    # пари, де пара виявлена, але слабше (менше сценаріїв розбіжності, ніж у кожного окремо)
    weaker = []
    for a, b, sa, sb, how, dif, c in rows:
        da = set(filter(None, single[a].get("розбіжності", "").split(",")))
        db = set(filter(None, single[b].get("розбіжності", "").split(",")))
        dd = set(filter(None, dif.split(",")))
        bd = set(filter(None, base.get("розбіжності", "").split(",")))
        if (da ^ bd or db ^ bd) and not (dd ^ bd) and how != "НІ":
            weaker.append((a, b))
    print(f"Пари, виявлені лише статично, хоча окремі мутанти давали розбіжності виконання: {len(weaker)}")
    for a, b in weaker:
        print("  часткове маскування виконання:", a, "+", b)


if __name__ == "__main__":
    main()

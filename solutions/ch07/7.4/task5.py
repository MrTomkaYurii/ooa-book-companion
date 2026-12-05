"""Exercise 7.4-5. An oracle for pre- and postconditions on pairs of states "before - after".

The "before" states are the reachable states of an order (search of section 7.3). The precondition of a candidate is
compared with the reference one on all states. For states where the reference precondition holds, the effect of the
contract and its mutants are executed; the candidate postcondition must give on every pair the same value as the
reference one (Q1 and Q2). Candidates are 10 answers of qwen3:14b (temperature 0.4, seeds 1-10), cached in runs/.
"""
import collections
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for p in ("chapters/ch07/code/p73", "chapters/ch07/code/p74", "tools", "solutions/common"):
    sys.path.insert(0, str(ROOT / p))
import llm  # noqa: E402
import model_validate as mv  # noqa: E402
import ocl_llm as L  # noqa: E402
from ssd_check import ocl_parse  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding="utf-8")
OP = "cancelOrder"

SPEC = ("Operation cancelOrder() of class Order (called by the customer). The customer may cancel an order only while "
        "it is created or paid. After the operation the order is cancelled. If the order was paid before the "
        "operation, a refund of the whole order total is issued to the customer.")


def mutate(nodes):
    """Mutants of the effect: removal of each action, value replacements and removal of the condition."""
    for i, (ln, text, kids) in enumerate(nodes):
        yield f"without \"{text}\"", nodes[:i] + nodes[i + 1:]
        for name, sub in mutate(kids):
            yield name, nodes[:i] + [(ln, text, sub)] + nodes[i + 1:]
        for old, new in (("PaymentKind::refund", "PaymentKind::payment"), ("money(order.totalValue", "money(100"),
                         ("OrderStatus::cancelled", "OrderStatus::delivered")):
            if old in text:
                yield f"{old} → {new}", nodes[:i] + [(ln, text.replace(old, new), kids)] + nodes[i + 1:]
        if text.startswith("if"):
            yield "condition removed", nodes[:i] + kids + nodes[i + 1:]


def as_oracle(w):
    w2 = w.snapshot()
    w2.__class__ = L.OracleWorld
    return w2


def value(ast, w, old=None):
    ev = mv.Evaluator(w)
    w.pre = old
    z = mv.Ref("o1")
    try:
        return bool(ev.ev(ast, {"self": z, "order": z}))
    except Exception:  # the candidate expression cannot be evaluated
        return "E"


def build_pairs(model, contracts):
    cmap = {c.name: c for c in contracts}
    c = cmap[OP]
    seen = mv.explore(model, contracts)[0]
    states = list(seen.values())
    ref_pre = [all(mv.Evaluator(w).ev(a, {"order": mv.Ref("o1")}) for _, a, _, _ in c.pre) for w in states]
    variants = [("reference effect", c.effect)] + list(mutate(c.effect))
    pairs = []
    for w, ok in zip(states, ref_pre):
        if not ok:
            continue
        for name, eff in variants:
            old, new = as_oracle(w), as_oracle(w)
            new.pre, new.new = old, set()
            try:
                mv.run_effect(new, eff, {"order": mv.Ref("o1")}, [])
            except mv.OclError:
                continue
            pairs.append((name, old, new))
    ref_post = [all(value(a, new, old) is True for _, a, _, _ in c.post) for _, old, new in pairs]
    return states, ref_pre, variants, pairs, ref_post


def parse(text):
    body = llm.code_block(text)
    body = re.sub(r"--.*", "", body)
    parts = re.split(r"^\s*(pre|post)\b[^:\n]*:(?!:)", body, flags=re.M)
    out = {"pre": [], "post": []}
    for kind, expr in zip(parts[1::2], parts[2::2]):
        out[kind].append(expr.strip())
    return out


def judge(exprs, evaluate, ref):
    """Verdict of the conjunction of expressions relative to the reference."""
    if not exprs:
        return "missing", None
    try:
        asts = [ocl_parse(e) for e in exprs]
    except Exception:
        return "invalid", None
    vec = []
    for i in range(len(ref)):
        vals = [evaluate(a, i) for a in asts]
        vec.append("E" if "E" in vals else all(vals))
    if "E" in vec:
        return "not evaluable", None
    extra = sum(v and not r for v, r in zip(vec, ref))     # the candidate accepts what the reference rejects
    missed = sum(r and not v for v, r in zip(vec, ref))    # the candidate rejects what the reference accepts
    kind = ("equivalent" if not extra and not missed else "weaker" if not missed
            else "stronger" if not extra else "incompatible")
    first = next((i for i, (v, r) in enumerate(zip(vec, ref)) if v != r), None)
    return kind, first


def main():
    model, contracts, _ = mv.load()
    states, ref_pre, variants, pairs, ref_post = build_pairs(model, contracts)
    killed = {n for (n, _, _), r in zip(pairs, ref_post) if not r}
    print(f"\"Before\" states: {len(states)}, the precondition holds in {sum(ref_pre)} of them")
    print(f"Effect variants: {len(variants)} (mutants {len(variants) - 1}); \"before - after\" pairs: {len(pairs)}")
    print(f"The reference postcondition rejects mutants: {len(killed)} of {len(variants) - 1}")
    print("Not detected by the reference:", "; ".join(n for n, _ in variants[1:] if n not in killed) or "none")

    prompt = (f"Class model (PlantUML):\n{L.model_text()}\n\n{SPEC}\n\n"
              "Write the precondition and postconditions of the operation in OCL 2.4 in an ```ocl``` block as:\n"
              "context Order::cancelOrder()\npre P: ...\npost Q1: ...\n"
              "Use only the names of the model; write enumeration literals as Enumeration::literal.")
    stats = collections.defaultdict(collections.Counter)
    for seed in range(1, 11):
        text = llm.ask(HERE, f"task5-s{seed}", prompt, seed=seed, num_predict=800)["content"]
        cand = parse(text)
        kp, _ = judge(cand["pre"], lambda a, i: value(a, as_oracle(states[i])), ref_pre)
        kq, first = judge(cand["post"], lambda a, i: value(a, pairs[i][2], pairs[i][1]), ref_post)
        stats["pre"][kp] += 1
        stats["post"][kq] += 1
        why = f" (first divergence: {pairs[first][0]})" if first is not None else ""
        print(f"\nseed {seed}: pre - {kp}; post - {kq}{why}")
        for k in ("pre", "post"):
            for e in cand[k]:
                print(f"   {k}: {' '.join(e.split())}")
    print("\nSummary:", {k: dict(v) for k, v in stats.items()})


main()

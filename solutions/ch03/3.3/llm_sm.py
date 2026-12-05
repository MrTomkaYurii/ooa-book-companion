"""Exercise 3.3-5. The order state machine from an LLM: the "state x event" matrix against listing 3.15.

  python solutions/ch03/3.3/llm_sm.py     - 3 runs (cache in runs/) and the comparison

State and event names are given in the request, otherwise the matrices are not comparable. Business rules are in
natural language. The reference is order_states_exec_v2.puml. 30 cells and actions (transition effects, entry, exit) are compared.
"""
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(HERE))
import sm_exec  # noqa: E402
from conformance_v2 import model_cell  # noqa: E402
from llm import ask, code_block  # noqa: E402

STATES = ["created", "paid", "preparing", "ready", "handedToCourier"]
EVENTS = ["after(15 min)", "courierPickedUp", "paymentConfirmed", "merchantAccepted", "confirmDelivery", "cancel"]
PROMPT = """Build a UML state machine of an order of a food delivery platform in PlantUML.
States (exactly these names): created, paid, preparing, ready, handedToCourier, delivered, cancelled.
Events (exactly these names): paymentConfirmed, merchantAccepted, courierPickedUp, confirmDelivery, cancel,
after(15 min).
Business rules:
1. A new order has the status "created"; the products are reserved.
2. If the payment is not confirmed within 15 minutes, the order is cancelled.
3. After the payment is confirmed the merchant is notified; when the merchant accepts the order, it is being prepared.
4. The customer may cancel the order until it is handed to the courier. After payment the money is refunded;
   if cooking has started, the merchant is compensated.
5. When cooking completes, the order becomes ready. The courier may pick up only a ready order.
6. If the courier reports "picked up" while the order is still being prepared, the event must be kept and handled after it is ready.
7. After handing over to the courier the customer is notified; the delivery is confirmed and the order is finished.
8. On cancellation the product reservation is released.
Syntax: transitions "A --> B : event / action"; the transition on completion of cooking has no event;
state actions "state A : entry / action" (also exit, do); a deferred event "state A : defer / event".
Action names: reserveProducts, releaseReservation, notifyMerchant, notifyCustomer, refundMoney,
compensateMerchant, cooking.
Answer with PlantUML only in a single ``` block, without explanations."""


def normalize(text):
    """Valid PlantUML that the simplified parser of sm_exec does not understand: aliases 'state "name" as id'
    and state actions without the word state. The content of the model does not change."""
    alias = dict((a, n) for n, a in re.findall(r'^\s*state\s+"([^"]+)"\s+as\s+(\w+)', text, re.M))
    out = []
    for line in text.splitlines():
        if re.match(r'^\s*state\s+"[^"]+"\s+as\s+\w+\s*$', line):
            continue
        head, sep, label = line.partition(" : ") if "-->" in line else (line, "", "")
        for a, n in alias.items():
            head = re.sub(r"\b" + a + r"\b", n, head)
        line = head + sep + label
        m = re.match(r"^\s*(?!state\b)([^\s:>-]+)\s*:\s*(entry|exit|do|defer)\s*/(.*)$", line)
        if m:
            line = f"state {alias.get(m.group(1), m.group(1))} : {m.group(2)} / {m.group(3).strip()}"
        out.append(line)
    return chr(10).join(out) + chr(10), len(alias)


def actions(trans, behav):
    effects = {(t["src"], t["trigger"], t["effect"]) for t in trans if t["effect"] and t["src"] != "[*]"}
    state = {(s, k, v) for s, d in behav.items() for k, v in d.items() if k in ("entry", "exit", "do")}
    return effects, state


def cell(trans, behav, s, e):
    kind, target = model_cell(trans, behav, s, e)
    return {"transition": target, "discarded": "-", "deferred": "defer"}[kind]


gold_t, gold_b = sm_exec.load(ROOT / "chapters/ch03/code/order_states_exec_v2.puml")
gold = {(s, e): cell(gold_t, gold_b, s, e) for s in STATES for e in EVENTS}
for seed in (1, 2, 3):
    rec = ask(HERE, f"sm_s{seed}", PROMPT, seed=seed)
    f = Path(tempfile.mkdtemp()) / "sm.puml"
    text, aliases = normalize(code_block(rec["content"]))
    f.write_text(text, encoding="utf-8")
    trans, behav = sm_exec.load(f)
    got = {k: cell(trans, behav, *k) for k in gold}
    diffs = [k for k in gold if gold[k] != got[k]]
    print(f"== run {seed}: transitions {len(trans)}; aliases expanded {aliases}; matching cells: {len(gold) - len(diffs)} of {len(gold)}")
    for s, e in diffs:
        print(f"   {s} x {e}: reference {gold[(s, e)]}, LLM {got[(s, e)]}")
    guards = [t for t in trans if t["guard"]]
    completion = [(t["src"], t["dst"]) for t in trans if t["trigger"] == "" and t["src"] != "[*]" and t["dst"] != "[*]"]
    print(f"   guards: {len(guards)}" + "".join(f" [{t['guard']}]" for t in guards)
          + f"; completion transitions: {completion}")
    (ge, gs), (le, ls) = actions(gold_t, gold_b), actions(trans, behav)
    print(f"   transition effects: reference {len(ge)}, matched {len(ge & le)}; missed {sorted(ge - le)}; extra {sorted(le - ge)}")
    print(f"   state actions: reference {len(gs)}, matched {len(gs & ls)}; missed {sorted(gs - ls)}; extra {sorted(ls - gs)}")

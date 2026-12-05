"""Exercise 5.4-6. An LLM proposes repair variants for the cash inconsistency.

  python solutions/ch05/5.4/llm_repair.py     - 3 runs (cache in runs/)

Input: domain model v3, state machine version 4 and the description of the inconsistency. The comparison with the tree
of figure 5.17 is done by hand (the variants are not named in the request); the script only prints the answers.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from llm import ask  # noqa: E402

clean = lambda p: "\n".join(l for l in p.read_text(encoding="utf-8").splitlines()
                            if not l.lstrip().startswith(("'", "skinparam", "hide")) and "[hidden]" not in l)
PROMPT = f"""An inconsistency was found in the models of a food ordering and delivery platform: the glossary says that a
courier carries PAID orders, while the enumeration PaymentMethod contains the value "cash" (payment on handover).
According to the order state machine an order cannot get into preparation without the event paymentConfirmed.
Propose all reasonable repair variants. For each: what exactly changes (elements of the model, of the state machine,
definitions), whether the change is compatible with existing data, who must take the decision. Mark partial repairs
that remove only one side of the contradiction. Answer briefly, as a numbered list.

== Domain model
{clean(ROOT / "chapters/ch05/code/p51/domain_v3.puml")}

== Order state machine
{clean(ROOT / "chapters/ch04/code/p43/order_states_v4.puml")}"""

for seed in (1, 2, 3):
    rec = ask(HERE, f"repair_s{seed}", PROMPT, seed=seed, num_predict=2500)
    print(f"===== run {seed} ({rec['eval_count']} tokens, {rec['done_reason']})")
    print(rec["content"].strip())

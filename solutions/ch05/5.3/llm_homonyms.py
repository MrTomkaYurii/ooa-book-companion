"""Exercise 5.3-6. An LLM looks for homonyms in the requirement texts of two services; comparison with table 5.23.

  python solutions/ch05/5.3/llm_homonyms.py     - 3 runs (cache in runs/)

The texts of the two services were written for the experiment (requirements_logistics.txt and requirements_finance.txt):
they use the words of table 5.23 naturally, in the senses of the contexts Delivery and Payments, without explaining
them. So the experiment checks detection of homonymy by usage, not by definitions.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from llm import ask, code_block  # noqa: E402

logistics = (HERE / "requirements_logistics.txt").read_text(encoding="utf-8")
finance = (HERE / "requirements_finance.txt").read_text(encoding="utf-8")
PROMPT = f"""Below are the requirements of two services of one food ordering and delivery platform. Find the terms that
both services use in DIFFERENT meanings. For each give the meaning in each service and one quotation from each text
(verbatim). Do not include terms whose meanings coincide.
Answer only with a JSON array [{{"term": "...", "logistics": "...", "finance": "...",
"logistics_quote": "...", "finance_quote": "..."}}] in a ``` block.

== Logistics service
{logistics}
== Finance service
{finance}"""

# table 5.23: terms that have a meaning both in Delivery and in Payments, or are given as a conflict
TABLE = {"order": "Delivery: an instruction to deliver; Payments: purpose of a payment, amount",
         "customer": "Delivery: recipient; Payments: payer",
         "status": "Delivery: stage of delivery; Payments: initiated/confirmed/declined/refunded"}
OTHER = {"product": "Delivery only", "address": "Delivery only", "price": "Payments only", "amount": "Payments only"}


def key(term):
    t = term.lower()
    return next((k for k in [*TABLE, *OTHER] if t.startswith(k[:5])), t)


norm = lambda s: " ".join(s.lower().replace('"', "").split()).strip(" .")
for seed in (1, 2, 3):
    rec = ask(HERE, f"homonyms_s{seed}", PROMPT, seed=seed)
    items = json.loads(code_block(rec["content"]))
    found = [key(i["term"]) for i in items]
    print(f"== run {seed}: terms {len(items)}")
    print(f"   of the conflicts of table 5.23 for these two services: {len(set(found) & set(TABLE))} of {len(TABLE)}; "
          f"missed: {', '.join(sorted(set(TABLE) - set(found))) or 'none'}")
    fake = 0
    for i in items:
        a = norm(i.get("logistics_quote", ""))
        b = norm(i.get("finance_quote", ""))
        ok_a, ok_b = bool(a) and a in norm(logistics), bool(b) and b in norm(finance)
        fake += not (ok_a and ok_b)
        k = key(i["term"])
        tag = "table 5.23" if k in TABLE else "another row of table 5.23" if k in OTHER else "outside the table"
        print(f"   [{tag}] {i['term']}: quotations verbatim: logistics {'yes' if ok_a else 'NO'}, finance "
              f"{'yes' if ok_b else 'NO'}")
        print(f"        logistics: {i.get('logistics', '')[:110]}")
        print(f"        finance:   {i.get('finance', '')[:110]}")
    print(f"   records with a non-verbatim quotation: {fake}")

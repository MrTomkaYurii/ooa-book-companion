"""Exercise 4.1-5. An LLM rewrites requirements_v1.json with the EARS patterns; checked by req_check.py.

  python solutions/ch04/4.1/llm_ears.py     - 3 runs (cache in runs/)

The model gets only identifiers and texts. Attributes and traces stay from version 1, so only the language sections of the
report (2-5, 7) are compared. New requirements added by the model (other identifiers) are listed separately.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from llm import ask, code_block  # noqa: E402

V1 = ROOT / "chapters/ch04/code/p41/requirements_v1.json"
spec = json.loads(V1.read_text(encoding="utf-8"))
texts = "\n".join(f"{r['id']}: {r['text']}" for r in spec["system_requirements"])
PROMPT = f"""Rewrite the system requirements of a food ordering and delivery platform using the EARS patterns, in English.
Patterns: ubiquitous ("The system shall ..."), event-driven ("When <event>, the system shall ..."), state-driven ("While <state>,
the system shall ..."), unwanted behaviour ("If <condition>, then the system shall ..."), optional ("Where <feature>,
the system shall ..."). The requirements must be unambiguous, singular and verifiable. Put state names in double quotes.
Order states: created, paid, preparing, ready, handedToCourier, delivered, cancelled.
Keep the identifiers. Answer only with a JSON array [{{"id": "SR-01", "text": "..."}}] in a ``` block.

{texts}"""


def sections(path):
    out = subprocess.run([sys.executable, str(ROOT / "tools/req_check.py"), str(path)], capture_output=True,
                         encoding="utf-8").stdout.splitlines()
    return [x for x in out if re.match(r"\s+SR-\S+ RR(1|2|3|4|5|6|9):", x)]


def language_issues(lines):
    codes = {}
    for x in lines:
        code = re.search(r"RR\d+", x).group(0)
        codes[code] = codes.get(code, 0) + 1
    return codes


base = sections(V1)
print(f"Version 1: language remarks {len(base)}: {language_issues(base)}")
v2 = {r["id"]: r["text"] for r in
      json.loads((ROOT / "chapters/ch04/code/p41/requirements_v2.json").read_text(encoding="utf-8"))["system_requirements"]}
for seed in (1, 2, 3):
    rec = ask(HERE, f"ears_s{seed}", PROMPT, seed=seed)
    answer = json.loads(code_block(rec["content"]))
    new = {a["id"]: a["text"] for a in answer}
    known = {r["id"] for r in spec["system_requirements"]}
    s = json.loads(json.dumps(spec))
    for r in s["system_requirements"]:
        r["text"] = new.get(r["id"], r["text"])
    for k in ("domain", "state_machine", "ocl", "adr"):
        s["models"][k] = "../../../../chapters/ch04/code/p41/" + spec["models"][k]
    s["models"]["c4"] = ["../../../../chapters/ch04/code/p41/" + x for x in spec["models"]["c4"]]
    f = HERE / "runs" / f"ears_s{seed}_spec.json"
    f.write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    found = sections(f)
    print(f"== run {seed}: requirements in the answer {len(answer)}; missing {sorted(known - set(new))}; "
          f"added {sorted(set(new) - known)}; language remarks {len(found)}: {language_issues(found)}")
    for line in found:
        print("  " + line.strip())

print("\nTexts of requirements with content defects (table 4.11): v1 -> the book's v2 -> LLM answers")
v1 = {r["id"]: r["text"] for r in spec["system_requirements"]}
runs = [{a["id"]: a["text"] for a in json.loads(code_block(
    json.loads((HERE / "runs" / f"ears_s{i}.json").read_text(encoding="utf-8"))["content"]))} for i in (1, 2, 3)]
for rid in ("SR-03", "SR-04", "SR-05", "SR-07", "SR-08", "SR-09", "SR-12", "SR-13", "SR-14", "SR-15", "SR-16", "SR-17"):
    print(f"{rid}\n   v1:   {v1[rid]}\n   book: {v2.get(rid, '- (removed)')}")
    for i, r in enumerate(runs, 1):
        print(f"   LLM{i}: {r.get(rid, '-')}")

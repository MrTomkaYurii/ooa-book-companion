"""Exercise 6.4-6. An activity diagram without contracts and with contracts in the context.

  python solutions/ch06/6.4/llm_order.py   (answers in runs/)

"Without contracts": the three runs of 6.1-6 (the same prompt and seeds). "With contracts": the file contracts_v2.ct is
added to the same prompt; limit, temperature and seeds are the same.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = HERE.parents[1] / "ch06/6.1/runs"
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from llm import ask, code_block  # noqa: E402

P54, P62 = ROOT / "chapters/ch05/code/p54", ROOT / "chapters/ch06/code/p62"
base_prompt = json.loads((BASE / "act_s1.json").read_text(encoding="utf-8"))["messages"][-1]["content"]
CONTRACTS = (P62 / "contracts_v2.ct").read_text(encoding="utf-8")
marker = "# UC"
assert marker in base_prompt
at = base_prompt.index(marker)
with_contracts = (base_prompt[:at] + "Contracts of the system operations (preconditions, effects, postconditions, the actor of each "
                  "operation). Make actions, guards and lanes consistent with them:\n```\n" + CONTRACTS + "```\n\n" + base_prompt[at:])


def check(path):
    r = subprocess.run([sys.executable, str(ROOT / "tools/activity_check.py"), str(path), "--domain",
                        str(P54 / "domain_v4.puml"), "--sm", str(P54 / "order_states_v5.puml")],
                       capture_output=True, encoding="utf-8", timeout=300)
    total = re.search(r"Summary: findings (\d+)", r.stdout)
    if not total:
        return "not read (" + ((r.stderr or r.stdout).strip().splitlines() or ["?"])[-1][:120] + ")"
    codes = re.findall(r"\[NO\s*\] (AD\d+): findings (\d+)", r.stdout)
    covered = re.search(r"covered by the activity: (\d+ of \d+)", r.stdout)
    text = path.read_text(encoding="utf-8")
    lanes = re.findall(r"(?m)^lane\s+([^:]+):", text)
    return (f"findings {total.group(1)} ({', '.join(f'{c}: {n}' for c, n in codes) or 'none'}); "
            f"state machine transitions covered {covered.group(1) if covered else '?'}; lanes: {', '.join(lanes) or 'none'}")


(HERE / "runs").mkdir(exist_ok=True)
for title, folder, prefix, prompt in (("without contracts", BASE.parent, "act", base_prompt),
                                      ("with contracts", HERE, "act_contracts", with_contracts)):
    print(f"== {title}")
    for seed in (1, 2, 3):
        record = ask(folder, f"{prefix}_s{seed}", prompt, seed=seed, num_predict=4000)
        path = folder / "runs" / f"{prefix}_s{seed}.act"
        path.write_text(code_block(record["content"]), encoding="utf-8", newline="\n")
        print(f"   run {seed} ({record['eval_count']} tokens, {record['done_reason']}): {check(path)}")

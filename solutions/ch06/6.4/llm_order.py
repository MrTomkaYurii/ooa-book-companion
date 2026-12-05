"""Завдання 6.4-6. Діаграма діяльності без контрактів і з контрактами в контексті.

  python solutions/ch06/6.4/llm_order.py   (відповіді в runs/)

«Без контрактів» — три прогони з 6.1-6 (той самий запит і зерна). «З контрактами» — до того самого запиту
додано файл contracts_v2.ct; ліміт, температура й зерна ті самі.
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

P54, P62 = ROOT / "chapters/ch05/code/p54-uk", ROOT / "chapters/ch06/code/p62-uk"
base_prompt = json.loads((BASE / "act_s1.json").read_text(encoding="utf-8"))["messages"][-1]["content"]
CONTRACTS = (P62 / "contracts_v2.ct").read_text(encoding="utf-8")
marker = "# UC"
assert marker in base_prompt
at = base_prompt.index(marker)
with_contracts = (base_prompt[:at] + "Контракти системних операцій (передумови, ефекти, постумови, актор кожної "
                  "операції). Узгодь із ними дії, умови й доріжки:\n```\n" + CONTRACTS + "```\n\n" + base_prompt[at:])


def check(path):
    r = subprocess.run([sys.executable, str(ROOT / "tools/activity_check_uk.py"), str(path), "--domain",
                        str(P54 / "domain_v4.puml"), "--sm", str(P54 / "order_states_v5.puml")],
                       capture_output=True, encoding="utf-8", timeout=300)
    total = re.search(r"Підсумок: зауважень (\d+)", r.stdout)
    if not total:
        return "не прочитано (" + ((r.stderr or r.stdout).strip().splitlines() or ["?"])[-1][:120] + ")"
    codes = re.findall(r"\[(?:НІ|ні)\s*\] (АД\d+): зауважень (\d+)", r.stdout)
    covered = re.search(r"покритих діяльністю: (\d+ з \d+)", r.stdout)
    text = path.read_text(encoding="utf-8")
    lanes = re.findall(r"(?m)^доріжка\s+([^:]+):", text)
    return (f"зауважень {total.group(1)} ({', '.join(f'{c} — {n}' for c, n in codes) or 'немає'}); "
            f"переходів автомата покрито {covered.group(1) if covered else '?'}; доріжки: {', '.join(lanes) or 'немає'}")


(HERE / "runs").mkdir(exist_ok=True)
for title, folder, prefix, prompt in (("без контрактів", BASE.parent, "act", base_prompt),
                                      ("з контрактами", HERE, "act_contracts", with_contracts)):
    print(f"== {title}")
    for seed in (1, 2, 3):
        record = ask(folder, f"{prefix}_s{seed}", prompt, seed=seed, num_predict=4000)
        path = folder / "runs" / f"{prefix}_s{seed}.act"
        path.write_text(code_block(record["content"]), encoding="utf-8", newline="\n")
        print(f"   прогін {seed} ({record['eval_count']} токенів, {record['done_reason']}): {check(path)}")

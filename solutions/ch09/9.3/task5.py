"""FOR UKRAINIAN TEXT: recorded experiment on the Ukrainian model, prompts and answers.

Завдання 9.3-5. Переклад моделі v6 у SysML v2 локальною LLM (запит готує uml2sysml.py llm).

3 прогони qwen3:14b; відповіді кешуються в runs/. Підраховується лише присутність конструкцій і деякі
ознаки синтаксису UML/OCL, чужого SysML v2. Інструментальної перевірки синтаксису немає.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "solutions/common"))
import llm  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding="utf-8")
PROMPT = (ROOT / "chapters/ch09/code/p93-uk/out/llm_prompt.txt").read_text(encoding="utf-8")
RULE = (ROOT / "chapters/ch09/code/p93-uk/out/domain_v6.sysml").read_text(encoding="utf-8")
INVS = re.findall(r"^inv (\w+?)(?:_|:)", (ROOT / "chapters/ch07/code/p73-uk/delivery_v7.ocl").read_text(encoding="utf-8"), re.M)

CHECKS = {
    "part def": r"\bpart def\b", "attribute def": r"\battribute def\b", "enum def": r"\benum def\b",
    "ref part": r"\bref part\b", "assert constraint": r"\bassert constraint\b", "default": r"\bdefault\b",
    "state def": r"\bstate def\b", "transition": r"\btransition\b", "action def": r"\baction def\b",
}
FOREIGN = {
    "`class`": r"^\s*class\s", "`<>` замість `!=`": r"<>", "`context`/`inv` OCL": r"^\s*(context|inv)\b",
    "`Type::allInstances`": r"allInstances", "`self.`": r"\bself\.", "стрілки асоціацій PlantUML": r"\"\s*(\*--|--)\s*\"",
}


def measure(name, text):
    invs = sum(1 for i in INVS if re.search(rf"\b{i}_", text))
    print(f"\n{name}: рядків {len(text.splitlines())}; назв інваріантів {invs} з {len(INVS)}; "
          f"дужки {{}}: {text.count('{')}/{text.count('}')}")
    print("  конструкції: " + ", ".join(f"{k} {len(re.findall(v, text, re.M))}" for k, v in CHECKS.items()))
    print("  чужий синтаксис: " + (", ".join(f"{k} {len(re.findall(v, text, re.M))}" for k, v in FOREIGN.items()
                                             if re.search(v, text, re.M)) or "не виявлено"))


measure("правиловий переклад (книга)", RULE)
for seed in (1, 2, 3):
    r = llm.ask(HERE, f"task5-s{seed}", PROMPT, seed=seed, num_predict=7000)
    code = llm.code_block(r["content"])
    (HERE / f"task5-s{seed}.sysml").write_text(code, encoding="utf-8", newline="\n")
    measure(f"LLM, зерно {seed} (завершення: {r['done_reason']})", code)

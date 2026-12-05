"""Exercise 9.3-5. Translation of model v6 into SysML v2 by a local LLM (the prompt is prepared by uml2sysml.py llm).

3 runs of qwen3:14b; answers are cached in runs/. Only the presence of constructs and some features of UML/OCL syntax
foreign to SysML v2 are counted. There is no tool check of the syntax.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "solutions/common"))
import llm  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding="utf-8")
PROMPT = (ROOT / "chapters/ch09/code/p93/out/llm_prompt.txt").read_text(encoding="utf-8")
RULE = (ROOT / "chapters/ch09/code/p93/out/domain_v6.sysml").read_text(encoding="utf-8")
INVS = re.findall(r"^inv (\w+?)(?:_|:)", (ROOT / "chapters/ch07/code/p73/delivery_v7.ocl").read_text(encoding="utf-8"), re.M)

CHECKS = {
    "part def": r"\bpart def\b", "attribute def": r"\battribute def\b", "enum def": r"\benum def\b",
    "ref part": r"\bref part\b", "assert constraint": r"\bassert constraint\b", "default": r"\bdefault\b",
    "state def": r"\bstate def\b", "transition": r"\btransition\b", "action def": r"\baction def\b",
}
FOREIGN = {
    "`class`": r"^\s*class\s", "`<>` instead of `!=`": r"<>", "`context`/`inv` OCL": r"^\s*(context|inv)\b",
    "`Type::allInstances`": r"allInstances", "`self.`": r"\bself\.", "PlantUML association arrows": r"\"\s*(\*--|--)\s*\"",
}


def measure(name, text):
    invs = sum(1 for i in INVS if re.search(rf"\b{i}_", text))
    print(f"\n{name}: lines {len(text.splitlines())}; invariant names {invs} of {len(INVS)}; "
          f"braces {{}}: {text.count('{')}/{text.count('}')}")
    print("  constructs: " + ", ".join(f"{k} {len(re.findall(v, text, re.M))}" for k, v in CHECKS.items()))
    print("  foreign syntax: " + (", ".join(f"{k} {len(re.findall(v, text, re.M))}" for k, v in FOREIGN.items()
                                             if re.search(v, text, re.M)) or "none found"))


measure("rule-based translation (9.3)", RULE)
for seed in (1, 2, 3):
    r = llm.ask(HERE, f"task5-s{seed}", PROMPT, seed=seed, num_predict=7000)
    code = llm.code_block(r["content"])
    (HERE / f"task5-s{seed}.sysml").write_text(code, encoding="utf-8", newline="\n")
    measure(f"LLM, seed {seed} (finish: {r['done_reason']})", code)

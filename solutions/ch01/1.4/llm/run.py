"""Exercise 1.4-5. Runs by protocol.md: mode A (code at once) and B (four steps), 3 attempts each.

Deviation from the protocol: 3 attempts instead of 5; the only check between the steps of B is check_domain_model.py after
step 1 (one retry), no human review of steps 2 and 3. Tests: checks.py through the interface of the system operation.
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "solutions/common"))
import llm  # noqa: E402

PROTO = (HERE / "protocol.md").read_text(encoding="utf-8")
IFACE = PROTO.split("```text\n")[1].split("```")[0]
SPEC = (ROOT / "chapters/ch05/code/p54/uc_specs_v3.md").read_text(encoding="utf-8")
UC1 = SPEC[SPEC.index("# UC1"):SPEC.index("# UC2")]
SYS = "You are a software engineer. Answer with a single code block, without explanations."


def ask(name, prompt, seed):
    return llm.ask(HERE, name, prompt, seed=seed, temperature=0.7, num_predict=3500, num_ctx=12000, system=SYS)["content"]


def check(code, name):
    f = HERE / "answers" / name
    f.parent.mkdir(exist_ok=True)
    f.write_text(code, encoding="utf-8", newline="\n")
    r = subprocess.run([sys.executable, "-X", "utf8", str(HERE / "checks.py"), str(f)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=60)
    print(f"{name}:\n{r.stdout.strip()}{r.stderr.strip()[-300:]}")


sys.stdout.reconfigure(encoding="utf-8")
for i in (1, 2, 3):
    a = ask(f"A{i}", f"{UC1}\nImplement this use case in Python 3.12 as a single module. {IFACE}", i)
    check(llm.code_block(a), f"A{i}.py")
    p1 = (f"{UC1}\nFrom the text of UC1 build a domain model in PlantUML: only concepts, attributes and associations with "
          "multiplicities; no operations, visibility or navigability.")
    m = llm.code_block(ask(f"B{i}-1", p1, i))
    mf = HERE / "answers" / f"B{i}_model.puml"
    mf.parent.mkdir(exist_ok=True)
    mf.write_text(m, encoding="utf-8", newline="\n")
    r = subprocess.run([sys.executable, str(ROOT / "tools/check_domain_model.py"), str(mf)], capture_output=True,
                       text=True, encoding="utf-8")
    print(f"B{i} model: check_domain_model exit code {r.returncode}")
    if r.returncode:
        m = llm.code_block(ask(f"B{i}-1r", f"{p1}\nPrevious answer:\n{m}\nViolations:\n{r.stdout}\nFix them.", i))
        mf.write_text(m, encoding="utf-8", newline="\n")
    s = llm.code_block(ask(f"B{i}-2", f"{UC1}\nModel:\n{m}\nBuild the SSD and the contract of the operation place_order: "
                           "preconditions P1..., postconditions in the five Larman categories, the atomicity requirement.", i))
    d = llm.code_block(ask(f"B{i}-3", f"Model:\n{m}\nContract:\n{s}\nAssign responsibilities with the GRASP patterns: a design "
                           "sequence diagram and class diagram in PlantUML; justify every decision with a pattern.", i))
    c = ask(f"B{i}-4", f"Design model:\n{d}\nContract:\n{s}\nImplement the design model in Python; in comments give "
            f"the codes of the contract items. {IFACE}", i)
    check(llm.code_block(c), f"B{i}.py")

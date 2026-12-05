"""Exercise 6.2-5. SSD and contracts of UC5 from an LLM: a simple prompt and the template of listing 6.12.

  python solutions/ch06/6.2/llm_ssd.py      (answers are cached in runs/; without Ollama only the evaluation)

Check with tools/ssd_check.py:
  A: the model's SSD with the REFERENCE contracts (comparable for both prompts);
  B: only for the template: the model's UC5 contracts instead of the reference ones, scenarios s5 and s6 are executed.
Only remarks that the reference does not have are counted. The simple prompt does not ask for contracts.
"""
import collections
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from llm import ask  # noqa: E402

P54, P62 = ROOT / "chapters/ch05/code/p54", ROOT / "chapters/ch06/code/p62"
SPECS = (P54 / "uc_specs_v3.md").read_text(encoding="utf-8")
UC5 = re.search(r"(?ms)^# UC5 .*?(?=^# UC\d|\Z)", SPECS).group(0).strip()
DOMAIN = (P62 / "domain_v5.puml").read_text(encoding="utf-8")
SM = (P54 / "order_states_v5.puml").read_text(encoding="utf-8")
CONTRACTS = (P62 / "contracts_v2.ct").read_text(encoding="utf-8")
OPS = ("cancelOrder", "cancelByOperator")

SIMPLE = f"Build a sequence diagram for the use case. Answer with PlantUML in a single ``` block.\n\n{UC5}"
TEMPLATE = f"""Role: you are an analyst building an analysis model (not a design) in UML 2.5.1.
Input:
  [SPECIFICATION]
{UC5}
  [MODEL]
{DOMAIN}
  [STATE MACHINE]
{SM}
Task 1. Build the SSD in PlantUML:
  - participants: only the actors of the specification and one lifeline ":Delivery platform" <<system>>;
  - no controllers, services or databases;
  - operation names express the actor's intent (verb + model concept), parameters are model concepts;
  - every extension is an alt/opt/loop/break fragment whose condition starts with the extension identifier
    (for example "4a: ..."), or a comment "' outside SSD: <id> - <reason>";
  - external systems are asynchronous messages (->>), a time event is a found message ([->>).
Task 2. For every operation that changes state write a contract in the format:
  operation <name>(<parameter> : <type>, ...)
    event: <event of the state machine or empty>
    pre <name>: <OCL expression>
    effect: create | set | link | unlink | if | for
    post <name>: <OCL expression: a property of the result, not a copy of the effect>
  Use only the classes, attributes, roles and literals of [MODEL];
  set all mandatory attributes and links of new objects;
  change the status only by transitions of [STATE MACHINE].
Task 3. List the questions the specification does not answer
  (do not invent answers, mark them "OPEN").

Technical requirements for the layout (so that a tool can read the answer):
  - the first ``` block is the SSD; at the start of the diagram a line "' use case: UC5"; declare the system lifeline as:
    participant ":Delivery platform" as S <<system>>
  - the second ``` block holds the contracts; each ends with a line "end"; effect lines are indented under "effect:",
    one action per line, for example "set order.status := OrderStatus::cancelled",
    "create p : Payment", "link order.payments += p", "unlink d.courier", "let d := order.delivery"."""


def blocks(text):
    return [b.strip() + "\n" for b in re.findall(r"```[A-Za-z]*[ \t]*\r?\n(.*?)```", text, re.S)]


def check(folder, ssd, contracts, scenarios):
    args = [sys.executable, "-I", ROOT / "tools/ssd_check.py", "--model", folder / "domain_v5.puml",
            "--sm", P54 / "order_states_v5.puml", "--ocl", folder / "delivery_v3.ocl",
            "--uc", ROOT / "chapters/ch04/code/p43/uc_v3_client.puml",
            ROOT / "chapters/ch04/code/p43/uc_v3_seller_courier.puml", "--specs", P54 / "uc_specs_v3.md",
            "--contracts", contracts, "--ssd", *ssd, "--json", folder / "report.json"]
    if scenarios:
        args += ["--scenario", *scenarios]
    (folder / "report.json").unlink(missing_ok=True)
    r = subprocess.run([str(a) for a in args], capture_output=True, encoding="utf-8")
    if not (folder / "report.json").exists():
        return None, (r.stderr or r.stdout).strip().splitlines()[-1]
    found = json.loads((folder / "report.json").read_text(encoding="utf-8"))["findings"]
    return {(f["rule"], f["file"], f["message"]) for f in found}, ""


def report(label, found, base, note=""):
    if found is None:
        print(f"   {label}: the tool did not read the model: {note[:200]}")
        return
    new = found - base
    # scenarios expect rejection by the NAME of the reference precondition; another name in the model is not its defect
    renamed = {x for x in new if x[0] == "CO7" and "rejection by" in x[2]}
    new -= renamed
    if renamed:
        label += f" [differences only in a precondition name not counted: {len(renamed)}]"
    counts = collections.Counter(r for r, _, _ in new)
    print(f"   {label}: new remarks {len(new)}: "
          + (", ".join(f"{r}: {n}" for r, n in sorted(counts.items())) or "none"))
    for rule, file, text in sorted(new)[:14]:
        print(f"      [{rule}] {file}: {text[:170]}")


def normalise(contracts):
    """ssd_check.py is sensitive to indentation: align it without changing the text; drop an empty "event:"."""
    out, base = [], None
    for line in contracts.splitlines():
        text = line.strip()
        if not text or text == "event:":
            continue
        if text.startswith("operation ") or text == "end":
            out.append(text)
            base = None
        elif re.match(r"(?:(?:event|use case|actor|requirements|changes):|(?:pre|post)\s|effect:)", text):
            out.append("  " + text)
            base = None
        else:                                            # an effect action: keep the relative nesting
            indent = len(line) - len(line.lstrip())
            base = indent if base is None else min(base, indent)
            out.append("    " + " " * (indent - base) + text)
    return "\n".join(out) + "\n"


def merged(llm_contracts):
    """Reference contracts with the UC5 operation contracts replaced by the model's."""
    text = CONTRACTS
    for op in OPS:
        start = text.index(f"operation {op}(")
        end = text.index("\nend", start) + len("\nend")
        text = text[:start] + text[end:]
    own = re.sub(r"(?m)^\s*roles:.*?^\s*end\s*$", "", llm_contracts, flags=re.S)
    return text.rstrip() + "\n\n" + normalise(own)


def main():
    tmp = Path(tempfile.mkdtemp(prefix="ssd_llm_"))
    folder = tmp / "m"
    shutil.copytree(P62, folder)
    others = [folder / f"ssd_uc{x}.puml" for x in ("1", "2", "3_6", "7_8", "4")]
    scenarios = [folder / "s5_cancel.json", folder / "s6_operator.json"]
    reference = folder / "ssd_uc5.puml"
    base_static, _ = check(folder, [reference], folder / "contracts_v2.ct", [])
    base_run, _ = check(folder, [*others, reference], folder / "contracts_v2.ct", scenarios)
    for style, prompt in (("simple", SIMPLE), ("template", TEMPLATE)):
        for seed in (1, 2, 3):
            record = ask(HERE, f"ssd_{style}_s{seed}", prompt, seed=seed, num_predict=4000)
            found = blocks(record["content"])
            print(f"== {style}, run {seed}: {record['eval_count']} tokens, {record['done_reason']}, blocks {len(found)}")
            ssd_text = next((b for b in found if "@startuml" in b or "->" in b), None)
            if not ssd_text:
                print("   no SSD found")
                continue
            ssd = folder / "ssd_uc5.puml"
            original = (P62 / "ssd_uc5.puml").read_text(encoding="utf-8")
            ssd.write_text(ssd_text, encoding="utf-8")
            (HERE / "runs" / f"ssd_{style}_s{seed}.puml").write_text(ssd_text, encoding="utf-8", newline="\n")
            result, note = check(folder, [ssd], folder / "contracts_v2.ct", [])
            report("A (SSD with the reference contracts)", result, base_static, note)
            contracts_text = next((b for b in found if "operation " in b), None) if style == "template" else None
            if contracts_text:
                (HERE / "runs" / f"ssd_{style}_s{seed}.ct").write_text(contracts_text, encoding="utf-8", newline="\n")
                combined = folder / "contracts_llm.ct"
                combined.write_text(merged(contracts_text), encoding="utf-8")
                result, note = check(folder, [*others, ssd], combined, scenarios)
                report("B (the model's SSD and contracts, scenarios s5, s6)", result, base_run, note)
                print("   operations in the model's contracts: "
                      + ", ".join(re.findall(r"(?m)^\s*operation\s+([^\s(]+)", contracts_text)))
            elif style == "template":
                print("   no contracts found in the answer")
            ssd.write_text(original, encoding="utf-8")
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()

"""Exercise 6.3-5. A hierarchical state machine from an LLM: a simple prompt and the template of listing 6.18.

  python solutions/ch06/6.3/llm_hsm.py      (answers are cached in runs/)

In the template [EXAMPLE] is an invented fragment about another entity (a courier's shift) and not a fragment of v6, so
as not to hint at the answer. [CONTRACTS] is generated from contracts_v2.ct.
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from llm import ask, code_block  # noqa: E402

V5 = ROOT / "chapters/ch05/code/p54/order_states_v5.puml"
P62, P63 = ROOT / "chapters/ch06/code/p62", ROOT / "chapters/ch06/code/p63"
FLAT = V5.read_text(encoding="utf-8")
CONTRACTS_FILE = P62 / "contracts_v2.ct"
SCENARIOS = sorted(P63.glob("w*.json"))


def contract_summary():
    out = []
    for block in re.findall(r"(?ms)^operation .*?^end", CONTRACTS_FILE.read_text(encoding="utf-8")):
        name = re.match(r"operation\s+([^\s(]+)", block).group(1)
        event = re.search(r"(?m)^\s*event:\s*(.+)$", block)
        if not event:
            continue
        pre = [m for m in re.findall(r"(?m)^\s*pre \S+ (.+)$", block) if "status" in m]
        new = re.findall(r"set \S+\.status := OrderStatus::(\S+)", block)
        out.append(f"{name}: event \"{event.group(1).strip()}\"; precondition on status: "
                   f"{'; '.join(pre) or 'none'}; new status: {', '.join(new) or 'unchanged'}")
    return "\n".join(out)


MODEL_PART = """enumeration OrderStatus: created, paid, preparing, ready, handedToCourier, delivered, cancelled
attributes of Order available to guards: paymentMethod : {card, cash, wallet}"""
EXAMPLE = """state CourierShift {
  [*] --> free
  free --> busy : takeOrder
  busy --> free : finishOrder
}
CourierShift --> offShift : endShift"""
SIMPLE = ("Restructure this flat state machine into a hierarchical one. Answer with PlantUML in a single ``` block.\n\n"
          + FLAT)
TEMPLATE = f"""Role: you are an analyst refining the life cycle state machine of a UML 2.5.1 class
      (execution semantics PSSM: an internal transition has priority, RTC).
Input:
  [STATE MACHINE]
{FLAT}
  [CONTRACTS]
{contract_summary()}
  [MODEL]
{MODEL_PART}
  [EXAMPLE]
{EXAMPLE}
Step 1. Build the "state x event" matrix for [STATE MACHINE]: transition / deferred / discarded.
Step 2. Find groups of states with common transitions and independent aspects of behaviour.
        For each propose a composite state or a region and explain why.
Step 3. Build the hierarchical state machine in PlantUML:
  - every region has [*];
  - the states of the status enumeration are in one region only;
  - regions are synchronised by the guard oclIsInState(...), not by doActivity;
  - do not introduce do/... for actor actions;
  - keep all guards of [STATE MACHINE] unless you explain their change.
Step 4. For every contract of [CONTRACTS] show the transition that handles the event in every
        allowed state.
Step 5. List the scenarios in which the behaviour of the new machine differs from [STATE MACHINE],
        and for each whether it is intentional. Mark the undetermined "OPEN".
Give the final machine of step 3 in one ```plantuml block (from @startuml to @enduml)."""


def puml(text):
    found = [b for b in re.findall(r"```[A-Za-z]*[ \t]*\r?\n(.*?)```", text, re.S) if "-->" in b]
    if found:
        return max(found, key=len).strip() + "\n"
    m = re.search(r"@startuml.*?(@enduml|\Z)", text, re.S)
    return m.group(0).strip() + "\n" if m else code_block(text)


def normalise(text):
    """Accepts two notations allowed by PlantUML but not by the subset of hsm.py, without changing the content:
    a "package ... { }" wrapper and the line 'state "Label" as name : action; action'."""
    lines, wrappers, depth = [], [], 0
    for line in text.splitlines():
        s = line.strip()
        if re.match(r"package\b.*\{$", s):
            wrappers.append(depth)
            depth += 1
            continue
        if s.endswith("{"):
            depth += 1
        elif s == "}":
            depth -= 1
            if wrappers and wrappers[-1] == depth:
                wrappers.pop()
                continue
        m = re.match(r'state\s+"[^"]*"\s+as\s+([^\s:{]+)\s*(?::\s*(.*))?$', s)
        if m:
            name, rest = m.group(1), (m.group(2) or "").strip()
            actions = re.split(r"[;,]\s*(?=(?:entry|exit|do|defer)\s*/)", rest) if rest else []
            lines += [f"state {name} : {a.strip()}" for a in actions] or [f"state {name}"]
            continue
        lines.append(line)
    return "\n".join(lines) + "\n"


def hsm(*args):
    r = subprocess.run([sys.executable, str(ROOT / "tools/hsm.py"), *map(str, args)], capture_output=True,
                       encoding="utf-8", timeout=300)
    return r.returncode, r.stdout, r.stderr


def evaluate(path):
    """Returns a dictionary: parsed, errors, warnings, divergences (or None), feedback (text for the repair)."""
    common = ["--model", P62 / "domain_v5.puml"]
    _, out, err = hsm("check", path, "--contracts", CONTRACTS_FILE, *common)
    total = re.search(r"Summary: errors (\d+), warnings (\d+)", out)
    if not total:
        last = (err or out).strip().splitlines()[-1][:300]
        return {"parsed": False, "message": last, "feedback": "hsm.py check could not read the model: " + last}
    notes = out.split("Findings:")[-1].strip() if "Findings:" in out else ""
    _, diff, err2 = hsm("diff", V5, path, *SCENARIOS, *common)
    summary = re.search(r"Summary: scenarios (\d+), divergences (\d+)", diff)
    bad = []
    lines = diff.splitlines()
    for i, line in enumerate(lines):
        if "DIVERGENCE" in line and ".json" in line:
            bad.append(line.strip() + " | " + (lines[i + 1].strip() if i + 1 < len(lines) else ""))
    feedback = ("hsm.py check:\n" + (notes or "no findings") + "\n\nhsm.py diff against the flat machine v5:\n"
                + ("\n".join(bad) if summary else "execution failed: " + (err2.strip().splitlines() or ["?"])[-1]))
    return {"parsed": True, "errors": int(total.group(1)), "warnings": int(total.group(2)),
            "divergences": int(summary.group(2)) if summary else None, "notes": notes, "bad": bad,
            "feedback": feedback}


def describe(result):
    if not result["parsed"]:
        return "not read: " + result["message"]
    diverge = "execution failed" if result["divergences"] is None else f"divergences from v5 {result['divergences']} of 9"
    return f"errors {result['errors']}, warnings {result['warnings']}; {diverge}"


def main():
    (HERE / "runs").mkdir(exist_ok=True)
    for style, prompt in (("simple", SIMPLE), ("template", TEMPLATE)):
        for seed in (1, 2, 3):
            record = ask(HERE, f"hsm_{style}_s{seed}", prompt, seed=seed, num_predict=6000)
            path = HERE / "runs" / f"hsm_{style}_s{seed}.puml"
            path.write_text(puml(record["content"]), encoding="utf-8", newline="\n")
            result = evaluate(path)
            print(f"== {style}, run {seed} ({record['eval_count']} tokens, {record['done_reason']}): {describe(result)}")
            if result["parsed"]:
                for line in result["notes"].splitlines()[:12]:
                    print("      " + line.strip()[:180])
                for line in result["bad"]:
                    print("      " + line[:180])
            machine_text = path.read_text(encoding="utf-8")
            composite = len(re.findall(r"(?m)^\s*state .*\{\s*$", machine_text))
            separators = len(re.findall(r"(?m)^\s*(?:--|\|\|)\s*$", machine_text))
            print(f"      composite states {composite}, region separators {separators}, "
                  f"oclIsInState guards {machine_text.count('oclIsInState')}")
            fixed = normalise(machine_text)
            if fixed != machine_text:
                target = path.with_suffix(".norm.puml")
                target.write_text(fixed, encoding="utf-8", newline="\n")
                again = evaluate(target)
                print(f"      after normalising the notation (no \"package\", actions on separate lines): {describe(again)}")
                if again["parsed"]:
                    for line in again["notes"].splitlines()[:8]:
                        print("         " + line.strip()[:170])


if __name__ == "__main__":
    main()

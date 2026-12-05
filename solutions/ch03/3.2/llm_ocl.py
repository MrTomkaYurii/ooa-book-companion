"""Exercise 3.2-5. OCL from an LLM for five business rules: with the description only and with the PlantUML model.

  python solutions/ch03/3.2/llm_ocl.py     - 3 runs per condition (cache in runs/) and the check with Eclipse OCL

Every expression is checked twice: parsing against the model and evaluation on examples that must give true and false.
"Correct" means it parses and all examples give the expected result.
"""
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from oclkit import DOMAIN, ocl, order, spec  # noqa: E402

sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from llm import ask  # noqa: E402

RULES = {
    "R1": "Every order has at least one item.",
    "R2": "The quantity in every order item is greater than zero.",
    "R3": "The order total (quantity x price over all items) is not less than the merchant's minimum order.",
    "R4": "If a delivery has an actual time, a courier is assigned to it.",
    "R5": "An order has no two items with the same product.",
}


def model_text():
    rows = [r.split("\t") for r in spec(DOMAIN).splitlines()]
    out = []
    for r in rows:
        if r[0] == "C":
            kind = "enum" if r[2] == "enum" else "class"
            body = [x[2] for x in rows if x[0] == "L" and x[1] == r[1]]
            body += [f"{x[2]} : {x[3]}" + (" [0..1]" if x[4] == "0" else "") for x in rows if x[0] == "A" and x[1] == r[1]]
            out.append(f"{kind} {r[1]} {{\n" + "".join(f"  {b}\n" for b in body) + "}")
    out.append("' associations: class.role : target [multiplicity]")
    out += [f"' {r[1]}.{r[2]} : {r[3]} [{r[4]}..{'*' if r[5] == '-1' else r[5]}]" for r in rows if r[0] == "R"]
    return "@startuml\n" + "\n".join(out) + "\n@enduml"


def prompt(with_model):
    p = ("Write OCL 2.4 invariants for five business rules of a food ordering and delivery platform.\n"
         + "\n".join(f"{k}. {v}" for k, v in RULES.items())
         + "\nFormat: each invariant separately in the form\ncontext <Class> inv <R1..R5>: <expression>\n"
           "Answer with these invariants only in a single ``` block, without explanations.")
    return p + ("\n\nModel:\n" + model_text() if with_model else "")


def delivery(name, actual, courier):
    rows = [("OBJ", name, "Delivery")]
    if actual:
        rows += [("OBJ", name + "-t", "DateTime"), ("SET", name + "-t", "value", "2026-05-01T13:00"),
                 ("SET", name, "actualTime", name + "-t")]
    if courier:
        rows += [("OBJ", name + "-c", "Courier"), ("SET", name, "courier", name + "-c")]
    return rows


CASES = {  # rule: [(object, commands, expected result)]
    "R1": [("a1", order("a1", [(1, 300, "pizza")]), True), ("a0", order("a0", []), False)],
    "R2": [("b1", order("b1", [(2, 150, "pizza")]), True), ("b0", order("b0", [(0, 150, "pizza"), (2, 150, "juice")]), False)],
    "R3": [("c1", order("c1", [(2, 150, "pizza")]), True), ("c2", order("c2", [(2, 100, "pizza")]), True),
           ("c0", order("c0", [(1, 120, "pizza")]), False), ("c3", order("c3", [(3, 90, "pizza")]), True)],
    "R4": [("d1", delivery("d1", True, True), True), ("d2", delivery("d2", False, False), True),
           ("d0", delivery("d0", True, False), False)],
    "R5": [("e1", order("e1", [(2, 150, "pizza"), (1, 80, "juice")]), True),
           ("e0", order("e0", [(1, 150, "pizza"), (1, 150, "pizza")]), False)],
}


def invariants(text):
    text = re.sub(r"```\w*", "", text)
    found = {}
    for m in re.finditer(r"context\s+(\S+)\s+inv\s+(R\d)\s*\w*\s*:(.*?)(?=\bcontext\b|\Z)", text, re.S):
        body = " ".join(re.sub(r"--.*", "", line) for line in m.group(3).splitlines())
        found.setdefault(m.group(2), (m.group(1), " ".join(body.split())))
    return found


def classify(message):
    if "Unrecognized variable" in message or "Cannot find property" in message:
        return "E1 non-existent property or operation"
    if "Unknown enumeration" in message:
        return "E4 non-existent literal"
    if "Cannot find operation" in message:
        return "E1/E2 operation not for this type"
    if "no class" in message:
        return "E1 non-existent class"
    return "syntax and other"


def evaluate(found):
    script, plan = [], []
    for key in RULES:
        if key in found:
            script.append(("INV", key, *found[key]))
            context = found[key][0]
            for name, rows, _expected in CASES[key]:
                script += rows
                # the invariant is evaluated on all objects of the context class in this example
                targets = [r[1] for r in rows if r[0] == "OBJ" and r[2] == context]
                plan.append((key, name, targets))
                script += [("CHECK", key, t) for t in targets]
    out = [line.split("\t") for line in ocl(script)] if script else []
    result = {}
    for key in RULES:
        if key not in found:
            result[key] = ("missing in the answer", "")
            continue
        parse = next(x for x in out if x[:2] == ["PARSE", key])
        if parse[2] != "ok":
            result[key] = ("does not parse: " + classify(parse[3]), parse[3])
            continue
        wrong = []
        for name, _rows, expected in CASES[key]:
            targets = next(t for k, n, t in plan if (k, n) == (key, name))
            values = [next((x[3] for x in out if x[:3] == ["CHECK", key, t]), "evaluation error") for t in targets]
            bad = [v for v in values if v not in ("true", "false")]
            got = bad[0] if bad else ("false" if "false" in values else "true") if values else "no context objects"
            if got != str(expected).lower():
                wrong.append(f"{name}: {got}, expected {str(expected).lower()}")
        result[key] = ("correct" if not wrong else "parses but wrong", "; ".join(wrong))
    return result


if __name__ == "__main__":
    (HERE / "llm_ocl_prompt.txt").write_text(prompt(True), encoding="utf-8", newline="\n")
    summary = {}
    for cond, with_model in (("description", False), ("model", True)):
        for seed in (1, 2, 3):
            rec = ask(HERE, f"ocl_{'model' if with_model else 'text'}_s{seed}", prompt(with_model), seed=seed)
            found = invariants(rec["content"])
            print(f"== condition '{cond}', run {seed}")
            for key, (verdict, detail) in evaluate(found).items():
                summary.setdefault(cond, Counter())[verdict] += 1
                ctx, expr = found.get(key, ("—", "—"))
                print(f"   {key} {verdict:<52} {ctx}: {expr[:90]}")
                if detail:
                    print(f"        {detail[:150]}")
    print("== Summary (15 expressions per condition)")
    for cond, c in summary.items():
        print(f"   {cond}: " + "; ".join(f"{k}: {v}" for k, v in sorted(c.items())))

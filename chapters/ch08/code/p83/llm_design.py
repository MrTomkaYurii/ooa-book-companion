"""Section 8.3. Responsibility assignment by a large language model, checked with grasp_check.py (8.1).

  python -I chapters/ch08/code/p83/llm_design.py run <condition> [-tT -sS]   - request to qwen3:14b (Ollama), cache in runs/
  python -I chapters/ch08/code/p83/llm_design.py eval                        - check of all runs

Conditions (each contains the class model, the list of 13 system operations, the .grasp format and one example):
  A  - "requirements": only operation names with use cases and actors (no contract effects);
  B  - "contracts": + effects and preconditions of the contracts (contracts_v6.ct);
  C  - "contracts + GRASP": + rules K1, C1, E1, V1 and the pointer to the aggregate root;
  D  - C + up to two iterations of repair by the grasp_check.py report.
"""
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "chapters/ch08/code/p81"))
sys.path.insert(0, str(ROOT / "chapters/ch07/code/p74"))
sys.stdout.reconfigure(encoding="utf-8")
import grasp_check as gc  # noqa: E402
from ocl_llm import model_text  # noqa: E402

RUNS = HERE / "runs"
CT = (ROOT / "chapters/ch07/code/p73/contracts_v6.ct").read_text(encoding="utf-8")
LLM, OLLAMA = "qwen3:14b", "http://localhost:11434/api/chat"

FORMAT = """Answer format - a textual description of design interactions (.grasp), without explanations, between the tags <GRASP> and </GRASP>:
  class <Name> «control»|«fabrication»|«repository»|«adapter»      - declaration of classes that are not in the model
  operation <systemOperation>
    <Sender> -> <Receiver> : <message>(arguments) [responsibility; responsibility]
The first message of every operation is sent by "System". Responsibilities in square brackets - what the message does:
"create X" (performed by the sender of the "create" message), "set X.attribute", "link X.role", "unlink X.role",
"know X.definition" (performed by the receiver). Several responsibilities of one kind: "set X.a, X.b"."""
EXAMPLE = """Example for one operation:
class KitchenController «control»
operation acceptOrder
  System -> KitchenController : acceptOrder(order)
  KitchenController -> Order : accept() [set Order.status]"""
RULES = """Rules of responsibility assignment (GRASP):
K1 Controller: a system event is received by a «control» class (one per use case or group of related operations); the
   controller does not change attributes and links of domain objects itself, it delegates.
C1 Creator: object X is created by a class that contains X (composition) or records X (association); not a controller.
E1 Expert: an attribute is set, a link is formed and a definition is computed by the owner of the data (class X).
V1 Visibility: a sender sends messages only to objects it has an association with, received as a parameter, created
   by it, or to fabrication classes; no navigation chains.
Order is the aggregate root: changes of items, delivery and payments go through Order.
Time, numbers, storage and the payment provider are fabricated classes ("fabrication", "repository", "adapter")."""
OPS = [c.name for c in gc.CONTRACTS]


def op_list():
    out = []
    for c in gc.CONTRACTS:
        out.append(f"- {c.name}({', '.join(n + ' : ' + t for n, t in c.params)}) — {c.uc}; actor: {c.actor}")
    return "\n".join(out)


def contracts_compact():
    """Contracts without service lines: header, pre, effect."""
    keep = []
    for ln in CT.splitlines():
        s = ln.strip()
        if s.startswith(("operation", "pre ", "effect:")) or (ln.startswith("    ") and not s.startswith("post")):
            keep.append(ln)
    return "\n".join(keep)


def build(cond):
    sys_p = ("You are a designer of object-oriented systems. Using the domain model, write the design interactions of "
             "the system operations: who receives the event, to whom it delegates and who performs every responsibility. "
             + FORMAT)
    user = f"-- Class model (PlantUML)\n{model_text()}\n-- System operations (13)\n{op_list()}\n"
    if cond in ("B", "C", "D"):
        user += f"-- Operation contracts (preconditions and effect)\n{contracts_compact()}\n"
    if cond in ("C", "D"):
        user += f"-- {RULES}\n"
    user += f"-- {EXAMPLE}\n-- Write the interactions for all 13 operations."
    return sys_p, user


def ollama(msgs, temp, seed):
    body = json.dumps({"model": LLM, "think": False, "stream": False, "messages": msgs,
                       "options": {"temperature": temp, "seed": seed, "num_predict": 4000, "num_ctx": 12288}}).encode()
    for attempt in range(5):
        try:
            req = urllib.request.Request(OLLAMA, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=1800) as r:
                d = json.loads(r.read())
            return d["message"]["content"], d.get("prompt_eval_count"), d.get("eval_count"), d.get("total_duration", 0) / 1e9
        except OSError:
            import time
            time.sleep(30)
    raise SystemExit("Ollama is not available")


def extract(text):
    m = re.search(r"<GRASP>(.*?)(?:</GRASP>|$)", text, re.S)
    s = m.group(1) if m else text
    s = re.sub(r"```\w*", "", s)
    return s.strip() + "\n"


def check_text(text, name):
    p = RUNS / f"{name}.grasp"
    p.write_text(text, encoding="utf-8")
    d = gc.Design(p, lenient=True)
    findings, metrics, owner, stats = gc.check(d)
    return d, findings, metrics


def feedback(d, findings):
    lines = [f"[{r}] {op}: {msg}" for r, op, _, msg in findings[:40]]
    lines += [f"unrecognised line {i}: \"{s}\"" for i, s in d.bad[:10]]
    return ("The checking tool found violations:\n" + "\n".join(lines) +
            "\nFix the description of interactions. Answer with the full description of all 13 operations between <GRASP> and </GRASP>.")


def cmd_run(cond, temp, seed):
    RUNS.mkdir(exist_ok=True)
    name = f"{cond}-t{temp}-s{seed}"
    if (RUNS / f"{name}.json").exists():
        print("cached:", name)
        return
    base = "C" if cond == "D" else cond
    sys_p, user = build(base)
    msgs = [{"role": "system", "content": sys_p}, {"role": "user", "content": user}]
    hist = []
    text, pt, ot, sec = ollama(msgs, temp, seed)
    msgs.append({"role": "assistant", "content": text})
    hist.append({"prompt_tokens": pt, "out_tokens": ot, "sec": sec})
    rounds = 1 if cond == "D" else 0
    for r in range(rounds):
        d, f, _ = check_text(extract(text), name)
        if not f and not d.bad:
            break
        msgs.append({"role": "user", "content": feedback(d, f)})
        text, pt, ot, sec = ollama(msgs, temp, seed)
        msgs.append({"role": "assistant", "content": text})
        hist.append({"prompt_tokens": pt, "out_tokens": ot, "sec": sec})
    (RUNS / f"{name}.json").write_text(json.dumps({"cond": cond, "temp": temp, "seed": seed, "messages": msgs,
                                                    "history": hist}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{name}: rounds {len(hist)}, {sum(h['sec'] for h in hist):.0f} s, prompt tokens {hist[0]['prompt_tokens']}")


def cmd_eval():
    rows = []
    for p in sorted(RUNS.glob("*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        text = extract(r["messages"][-1]["content"])
        d, findings, metrics = check_text(text, p.stem)
        by = {k: sum(1 for f in findings if f[0] == k) for k in ("K1", "R1", "C1", "E1", "V1")}
        ops = len([o for o in d.ops if o in OPS])
        cmap = {c.name: c for c in gc.CONTRACTS}
        extra = 0                                   # responsibilities absent from the contract effect (invented state changes)
        for op, st in d.ops.items():
            need = gc.duties(cmap[op]) if op in cmap else []
            for s_ in st:
                for du in s_["duties"]:
                    if du[2] == "*" or any(gc.matches(n, [du]) for n in need):
                        continue
                    extra += 1
        model_cls = set(gc.DOM["classes"])
        invented = sorted({x for st in d.ops.values() for s in st for x in (s["from"], s["to"])}
                          - model_cls - set(d.kinds) - {"System"})
        msgs = [s_ for st in d.ops.values() for s_ in st if s_["from"] != "System"]
        setters = sum(1 for s_ in msgs if re.match(r"(set|link|unlink)", s_["msg"]))
        setter_pct = round(100 * setters / len(msgs), 1) if msgs else 0
        row = {"run": p.stem, "setters, %": setter_pct, "condition": r["cond"], "operations": ops,
               "unrecognised": len(d.bad), **by, "violations": sum(by.values()), "invented responsibilities": extra,
               "assigned responsibilities": metrics["responsibilities"],
               "share of controllers": metrics["share of controller responsibilities, %"],
               "controllers": metrics["controllers"], "dependency pairs": metrics["dependency pairs"],
               "invented classes": invented, "rounds": len(r["history"]),
               "prompt tokens": r["history"][0]["prompt_tokens"], "s": round(sum(h["sec"] for h in r["history"]))}
        rows.append(row)
        print(f"{p.stem:12} op {ops:2}/13 unrec {len(d.bad):2} K1 {by['K1']:2} R1 {by['R1']:2} C1 {by['C1']:2} "
              f"E1 {by['E1']:2} V1 {by['V1']:2} | responsibilities {metrics['responsibilities']:2}/51, controllers "
              f"{metrics['share of controller responsibilities, %']:5.1f} %, number of controllers {metrics['controllers']}, "
              f"extra responsibilities {extra}, setters {setter_pct} %, classes outside the model {invented}")
    (HERE / "design_eval.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    if sys.argv[1] == "run":
        cond = sys.argv[2]
        temp = float(next((a[2:] for a in sys.argv if a.startswith("-t")), 0))
        seed = int(next((a[2:] for a in sys.argv if a.startswith("-s")), 1))
        cmd_run(cond, temp, seed)
    elif sys.argv[1] == "eval":
        cmd_eval()


if __name__ == "__main__":
    main()

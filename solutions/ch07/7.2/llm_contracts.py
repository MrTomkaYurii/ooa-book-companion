"""Exercise 7.2-6. OCL preconditions and postconditions from an LLM: without the state machine and with it and frames.

  python solutions/ch07/7.2/llm_contracts.py   (answers in runs/)

Preconditions and postconditions of three operations in contracts_v5.ct are replaced by the generated ones; effects,
frames and the other contracts stay reference ones. So the effect mutation analysis measures the strength of exactly the
generated assertions. For comparison the reference v5 and a variant "without pre and post" of these operations are
measured the same way.
"""
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit import HERE, P72, ROOT, analyse, cs, run  # noqa: E402

sys.path.insert(0, str(ROOT / "solutions/common"))
sys.stdout.reconfigure(encoding="utf-8")
from javarun import run as java  # noqa: E402
from llm import ask  # noqa: E402
from ocl_fix import fix  # noqa: E402

CT, OCL = P72 / "contracts_v5.ct", P72 / "delivery_v6.ocl"
REFERENCE = CT.read_text(encoding="utf-8")
P71 = ROOT / "chapters/ch07/code/p71"
OPS = {
    "paymentConfirmed": ("paymentConfirmed(order : Order, amount : Real)",
                         "the payment provider confirms that the customer has paid the whole order online"),
    "cancelOrder": ("cancelOrder(order : Order)",
                    "the customer cancels their order; if money has already been paid, it is refunded"),
    "confirmDelivery": ("confirmDelivery(order : Order, code : String)",
                        "the courier confirms handing over the order by the customer's code; cash is paid at handover"),
}
FRAMES = {op: re.search(rf"(?ms)^operation {op}\(.*?^\s*changes:\s*([^\n]+)", REFERENCE).group(1) for op in OPS}
MODEL_TEXT = cs.MODEL.read_text(encoding="utf-8")
SM_TEXT = cs.SM.read_text(encoding="utf-8")


def prompt(rich):
    text = f"""You are an analyst. From the domain model write OCL 2.4 contracts (preconditions and postconditions) for three
system operations. Association roles are named after the classes with a lower-case first letter: customer, order,
merchant, items, product, products, payments, delivery, deliveries, courier. The order total is given by the ready
definition order.totalValue : Real. Money is a value type with the attributes total and currency. Write enumeration
literals qualified: OrderStatus::created.
Operations:
""" + "".join(f"- {sig}: {what}\n" for sig, what in OPS.values()) + f"""
Answer format: one ``` block, for every operation:
context System::<signature>
pre <name>: <expression>
post <name>: <expression>

[MODEL]
{MODEL_TEXT}
"""
    if rich:
        text += f"\n[ORDER STATE MACHINE]\n{SM_TEXT}\n[FRAMES: what each operation is allowed to change]\n"
        text += "".join(f"{op}: {frame}\n" for op, frame in FRAMES.items())
    return text


def parse(answer):
    body = "\n".join(re.findall(r"```[A-Za-z]*[ \t]*\r?\n(.*?)```", answer, re.S)) or answer
    body = re.sub(r"--[^\n]*", "", re.sub(r"(?m)^\s*(end)?package.*$", "", body))
    out = {}
    for block in re.split(r"(?m)^\s*context\s+", body)[1:]:
        op = next((o for o in OPS if o in block.split("\n", 1)[0]), None)
        if not op:
            continue
        parts = re.split(r"(?m)^\s*(pre|post)\b", block)
        clauses = []
        for kind, chunk in zip(parts[1::2], parts[2::2]):
            m = re.match(r"\s*([\w\dʼ]*)\s*:(?!:)(.*)", chunk, re.S)
            if m:
                name = m.group(1) or f"{kind}{len(clauses) + 1}"
                clauses.append((kind, name, " ".join(m.group(2).split())))
        out[op] = clauses
    return out


def substitute(clauses_by_op):
    """Contracts v5 with the assertions of the three operations replaced by clauses_by_op."""
    lines, op, out = REFERENCE.split("\n"), None, []
    for line in lines:
        m = re.match(r"operation\s+([^\s(]+)", line)
        if m:
            op = m.group(1)
        if op in OPS and re.match(r"\s+(pre|post)\s", line):
            continue
        if op in OPS and line.strip() == "effect:":
            out += [f"  pre {n}: {e}" for k, n, e in clauses_by_op.get(op, []) if k == "pre"]
        if op in OPS and line == "end":
            out += [f"  post {n}: {e}" for k, n, e in clauses_by_op.get(op, []) if k == "post"]
            op = None
        out.append(line)
    return "\n".join(out)


def typecheck(found, tag):
    definition = ("context Order def: totalValue : Real = self.items->collect(i | i.price.total * "
                  "i.qty)->sum()")
    jobs = [f"# {op} {kind} {name}\n{definition}\ncontext System::{OPS[op][0]} : OclVoid\n{kind} {name}: {expr}"
            for op, clauses in found.items() for kind, name, expr in clauses]
    path = HERE / "runs" / f"{tag}.jobs.txt"
    path.write_text("\n====\n".join(jobs) + "\n", encoding="utf-8", newline="\n")
    _, out, err = java([P71 / "OclTypeCheck.java"], [P71 / "domain_v5_typed.ecore", path])
    summary = re.search(r"Summary: parsed without errors (\d+), with errors (\d+)", out)
    bad = re.findall(r"(?m)^ERR\s+([^\n]*)\n      ([^\n]*)", out)
    return (summary.groups() if summary else None), bad, err


def measure(text, label):
    path = Path(tempfile.mkdtemp()) / "contracts.ct"
    path.write_text(text, encoding="utf-8")
    mutants = [m for m in cs.mutants(text.split("\n")) if m[1] in OPS]
    base, rows = analyse(path, OCL, mutants=mutants)
    killed = sum(bool(r[4]) for r in rows)
    post = sum("CO5" in r[4] for r in rows)
    print(f"   {label}: false findings on the correct effect {len(base)}; mutants {len(rows)}, "
          f"detected {killed}, of them by postconditions (CO5) {post}")
    for rule, file, step, message in sorted(base)[:8]:
        print(f"      [{rule}] {file}:{step} {message[:170]}")


def main():
    (HERE / "runs").mkdir(exist_ok=True)
    print("== Reference points")
    reference = parse("\n".join(f"context System::{OPS[op][0]}\n" + "\n".join(
        x.strip() for x in re.search(rf"(?ms)^operation {op}\(.*?^end", REFERENCE).group(0).split("\n")
        if re.match(r"\s+(pre|post)\s", x)) for op in OPS))
    assert substitute(reference).split() == REFERENCE.split()
    measure(REFERENCE, "reference v5")
    measure(substitute({}), "without pre and post")
    for rich, title, tag in ((False, "model only", "plain"), (True, "model + state machine + frames", "rich")):
        for seed in (1, 2, 3):
            record = ask(HERE, f"ct_{tag}_s{seed}", prompt(rich), seed=seed, num_predict=3000)
            found = parse(record["content"])
            counts = [f"{op}: pre {sum(c[0] == 'pre' for c in v)}, post {sum(c[0] == 'post' for c in v)}"
                      for op, v in found.items()]
            print(f"== {title}, run {seed} ({record['eval_count']} tokens, {record['done_reason']})")
            print("   " + "; ".join(counts))
            if not found:
                continue
            total, bad, err = typecheck(found, f"ct_{tag}_s{seed}")
            print(f"   types: without errors {total[0]}, with errors {total[1]}" if total else f"   types: failure {err[-200:]}")
            for name, message in bad[:6]:
                print(f"      {name}: {message[:170]}")
            text = substitute(found)
            (HERE / "runs" / f"ct_{tag}_s{seed}.ct").write_text(text, encoding="utf-8", newline="\n")
            measure(text, "execution and mutants")
            fixed = {op: [(k, n, fix(e)) for k, n, e in clauses] for op, clauses in found.items()}
            if fixed != found:
                total, bad, err = typecheck(fixed, f"ct_{tag}_s{seed}.fixed")
                print(f"   after fixing the syntax only: types without errors {total[0]}, with errors {total[1]}"
                      if total else f"   types: failure {err[-200:]}")
                for name, message in bad[:8]:
                    print(f"      {name}: {message[:170]}")
                text = substitute(fixed)
                (HERE / "runs" / f"ct_{tag}_s{seed}.fixed.ct").write_text(text, encoding="utf-8", newline="\n")
                measure(text, "after the syntax fix: execution and mutants")


if __name__ == "__main__":
    main()

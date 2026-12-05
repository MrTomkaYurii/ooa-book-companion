"""Exercise 9.1-3. The regularities of the 9.1 pipeline on another case (a library), two stages: model and OCL.

The reference and OCL snapshots come from exercise 9.2-4 (30 of 30 mutants). OCL stage: with the class model (M) and
without it (B), 3 runs each; for M one round of repair by the engine messages. Model stage: 3 runs.
"""
import copy
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "solutions/common"))
import llm  # noqa: E402

HERE = Path(__file__).resolve().parent / "task3"
src = (ROOT / "solutions/ch09/9.2/task4.py").read_text(encoding="utf-8")
L = {"__file__": str(ROOT / "solutions/ch09/9.2/task4.py"), "__name__": "lib"}
exec(src, L)

RULES = {
    "L1_term": "The loan term is from 1 to 30 days.",
    "L2_returnAfterLoan": "A book cannot be returned earlier than the day of the loan.",
    "L3_extensions": "A loan can be extended at most twice.",
    "L4_debt": "The debt of a reader is never negative.",
    "L5_blocking": "A reader with a debt over 100 is blocked.",
    "L6_limit": "A reader holds at most 5 books.",
    "L7_blockedWithoutOpen": "A blocked reader has no unreturned books.",
    "L8_oneHolder": "A book cannot be lent to two readers at the same time.",
    "L9_uniqueCard": "The reader card number is unique.",
    "L10_publicationYear": "The publication year of a book is from 1450 to 2026.",
}
SYS = "You are an assistant of a business analyst. Answer only with what is asked, without explanations."
MODEL = (f"Class model (PlantUML):\n```plantuml\n{L['PUML']}```\nRoles: loan.reader, reader.loans, loan.book, "
         "book.loans. \"Returned\" means that returnDay is set.\n")
TAIL = ("Write every rule as an OCL invariant. Format - exactly two lines per rule:\ncontext <Class>\n"
        "inv <rule name>: <expression on one line>\nRules:\n" + "\n".join(f"{k}: {v}" for k, v in RULES.items()))

tmp = Path(tempfile.mkdtemp()) / "lib.puml"
tmp.write_text(L["PUML"], encoding="utf-8")
model = L["Model"](L["parse_domain"](str(tmp)), L["ROLES"])
worlds = [L["World"](model, copy.deepcopy(s), "2026-01-01T00:00", 1) for _, s in L["snapshots"]()]


def vector(cls, expr):
    ast = L["ocl_parse"](expr)
    out = []
    for w in worlds:
        ev = L["Evaluator"](w)
        out.append(all([bool(ev.ev(ast, {"self": r})) for r in w.all_instances(cls)]))
    return out


def score(answer):
    found, ctx = {}, None
    for line in answer.splitlines():
        line = line.strip().strip("`")
        if line.startswith("context"):
            ctx = line.split()[1].rstrip(":")
        m = re.match(r"inv\s+(L\d+)\w*\s*:\s*(.+)", line)
        if m:
            found[m.group(1)] = (ctx, m.group(2).strip())
    res, errors = {}, {}
    for name, cls, ref, _ in L["INV"]:
        k = name.split("_")[0]
        if k not in found:
            res[k], errors[k] = "missing", "the rule is not in the answer"
            continue
        try:
            res[k] = "correct" if vector(found[k][0], found[k][1]) == vector(cls, ref) else "wrong content"
        except Exception as e:  # noqa: BLE001
            res[k], errors[k] = "invalid", f"{found[k][1]} -> {str(e)[:100]}"
    return res, errors


def call(name, prompt, t, seed):
    return llm.ask(HERE, name, prompt, seed=seed, temperature=t, num_predict=1500, num_ctx=8192, system=SYS)["content"]


def show(label, res):
    v = list(res.values())
    print(f"{label:14} valid {v.count('correct') + v.count('wrong content'):2}/10, correct {v.count('correct'):2}/10  "
          + " ".join(f"{k}:{x}" for k, x in res.items() if x != "correct"))


sys.stdout.reconfigure(encoding="utf-8")
print("== OCL stage")
for t, seed in ((0.0, 1), (0.7, 2), (0.7, 3)):
    show(f"B (no) s{seed}", score(call(f"ocl-b-s{seed}", TAIL, t, seed))[0])
    first = call(f"ocl-m-s{seed}", MODEL + TAIL, t, seed)
    res, err = score(first)
    show(f"M (model) s{seed}", res)
    if err:
        fix = (MODEL + TAIL + f"\n\nYour previous answer:\n{first}\n\nThe OCL engine reported errors:\n"
               + "\n".join(f"{k}: {v}" for k, v in err.items()) + "\nFix them and give all 10 invariants.")
        show(f"M+repair s{seed}", score(call(f"ocl-r-s{seed}", fix, t, seed))[0])
print("== Model stage")
DESC = ("A library. A reader borrows books with a reader card. A loan has a term in days and can be extended. A debt "
        "is charged for overdue loans; debtors are blocked. A book has an inventory number and a publication year.")
for t, seed in ((0.0, 1), (0.7, 2), (0.7, 3)):
    a = call(f"model-s{seed}", f"Description:\n{DESC}\n\nBuild a domain model as one ```plantuml``` block "
             "(classes, attributes, associations with multiplicities). Do not add what is not in the description.", t, seed)
    print(f"s{seed}: classes: {re.findall(r'class +\"?([^\s\"{]+)', a)}; associations: {len(re.findall(r'--|o-|[*]-', a))}")

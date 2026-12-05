"""Exercise 9.1-1. The pipeline of figure 9.1 for requirement SR-L1 ("bonus points"), one run per stage (t=0, seed 1).

Every next stage receives the artifact ACCEPTED by the analyst (files task1/accepted_*), not the raw answer.
  python task1.py <stage>      stage: glossary | model | ocl | contract | duties | code
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "solutions/common"))
sys.path.insert(0, str(ROOT / "chapters/ch09/code/p91"))
import llm  # noqa: E402
import pipeline_demo as P  # noqa: E402

HERE = Path(__file__).resolve().parent / "task1"
REQ = (HERE / "reference.md").read_text(encoding="utf-8").split("**Requirement SR-L1.** ")[1].split("\n\n")[0]


def acc(name):
    return (HERE / f"accepted_{name}").read_text(encoding="utf-8")


def prompt(stage):
    model = f"Domain model (PlantUML):\n```plantuml\n{P.MODEL_CORE}```\n"
    if stage == "glossary":
        return (f"{model}New requirement:\n{REQ}\n\nTask: compile a glossary of the NEW concepts of the requirement: a table "
                "\"term | definition | synonyms\". Do not add concepts that are not in the requirement.")
    if stage == "model":
        return (f"{model}New requirement:\n{REQ}\nAccepted glossary:\n{acc('glossary.md')}\n\nTask: write ONLY THE CHANGES of "
                "the model (new attributes, classes, associations) in the same notation as one ```plantuml``` block.")
    full = (f"Domain model (PlantUML):\n```plantuml\n{P.MODEL_CORE}```\n"
            f"Accepted model changes:\n```plantuml\n{acc('model.puml')}```\n"
            "The order total is self.totalValue (UAH).\n")
    if stage == "ocl":
        return (f"{full}New requirement:\n{REQ}\n\nTask: write the OCL invariants that follow from the requirement as one "
                "```ocl``` block in the format\ncontext <Class>\ninv <Name>: <expression>")
    if stage == "contract":
        return (f"{full}Accepted invariants:\n```ocl\n{acc('inv.ocl')}```\nCurrent contract (contract language):\n```\n{P.OP}```\n"
                f"New requirement:\n{REQ}\n\nTask: rewrite the contract of placeOrder taking the requirement into account (new "
                "parameter, preconditions, effect). The full contract as one ``` block.")
    if stage == "duties":
        return (f"{full}Accepted contract:\n```\n{acc('contract.ct')}```\nNew requirement:\n{REQ}\n\n"
                "Assign the new responsibilities by GRASP: (1) check of the redemption limit; (2) decrease of the balance "
                "during checkout; (3) accrual of points after delivery; (4) return of points on cancellation. Format: "
                "for each a line \"Sender -> Receiver : message(arguments)\". Use case controllers: "
                "CheckoutController, DeliveryController, CancellationController.")
    if stage == "code":
        return (f"Accepted rules (invariants and contract):\n```ocl\n{acc('inv.ocl')}```\n```\n{acc('contract.ct')}```\n"
                f"Requirement:\n{REQ}\n\nWrite in Python (standard library only, amounts are whole UAH) the functions:\n"
                "accrued(total) -> points for a delivered order\n"
                "max_redeem(balance, total) -> the largest number of points that may be redeemed\n"
                "redeem(balance, total, points) -> (new_balance, amount_to_pay); violation of the rules raises ValueError\n"
                "cancel(balance, redeemed) -> the new balance after cancellation\nOne ```python``` block.")
    raise SystemExit("unknown stage")


sys.stdout.reconfigure(encoding="utf-8")
stage = sys.argv[1]
r = llm.ask(HERE, stage, prompt(stage), seed=1, temperature=0.0, num_predict=2500, num_ctx=12000, system=P.SYS)
(HERE / f"raw_{stage}.md").write_text(r["content"] + "\n", encoding="utf-8", newline="\n")
print(r["content"])

"""Exercise 2.3-2. Rename scenarios based on domain_v2.puml and the comparison model_diff ↔ model_diff_rename.

  python solutions/ch02/2.3/rename_cases/make_cases.py
"""
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BASE = HERE.parent / "project/models/domain_v2.puml"
base = BASE.read_text(encoding="utf-8")

ATTR = "  minOrder : Money\n"
HEAD = "@startuml domain_v2\n"
COURIER = [("class Courier {", "class DeliveryCourier {"), ("Courier : performed", "DeliveryCourier : performed"),
           ("Courier -[hidden]", "DeliveryCourier -[hidden]")]
SCENARIOS = {
    "A_explicit_attribute_rename": [
        (ATTR, "  minOrderAmount : Money\n"),
        (HEAD, HEAD + "' @rename Merchant.minOrder -> Merchant.minOrderAmount\n")],
    "B_unannotated_attribute_rename": [(ATTR, "  minOrderAmount : Money\n")],
    "C_removal_and_addition_of_different_attributes": [("  plannedTime : DateTime\n", "  deadline : DateTime\n")],
    "D_class_rename_without_annotation": COURIER,
    "G_class_rename_with_annotation": COURIER + [(HEAD, HEAD + "' @rename Courier -> DeliveryCourier\n")],
    "E_rename_with_type_change_without_annotation": [(ATTR, "  minOrderKopiykas : Integer\n")],
    "F_rename_with_type_change_with_annotation": [
        (ATTR, "  minOrderKopiykas : Integer\n"),
        (HEAD, HEAD + "' @rename Merchant.minOrder -> Merchant.minOrderKopiykas\n")],
}

for name, edits in SCENARIOS.items():
    t = base
    for a, b in edits:
        assert a in t, (name, a)
        t = t.replace(a, b, 1)
    f = HERE / f"{name}.puml"
    f.write_text(t, encoding="utf-8")
    print(f"=== {name}")
    for tool in ("tools/model_diff.py", "solutions/ch02/2.3/model_diff_rename.py"):
        r = subprocess.run([sys.executable, str(ROOT / tool), str(BASE), str(f)],
                           capture_output=True, text=True, encoding="utf-8")
        lines = [x for x in r.stdout.splitlines()[1:] if x.strip()]
        print(f"  {Path(tool).name}:")
        for x in lines:
            print("    " + x.strip())

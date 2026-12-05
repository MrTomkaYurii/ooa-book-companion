"""Exercise 5.4-2. Three repair variants for "which courier received the cash?" compared by model_evolution diff."""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.stdout.reconfigure(encoding="utf-8")
base = (ROOT / "chapters/ch05/code/p54/domain_v4.puml").read_text(encoding="utf-8")


def sub(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


variants = {
    "V1_association": sub(base, "Delivery \"0..*\" -- \"0..1\" Courier : performed by >\n",
                        "Delivery \"0..*\" -- \"0..1\" Courier : performed by >\n"
                        "Payment \"0..*\" -- \"0..1\" Courier : received in cash >\n"),
    "V2_attribute": sub(sub(base, "  time : DateTime\n}\nclass Delivery", "  time : DateTime\n  cashRecipient : "
                          "CourierId [0..1]\n}\nclass Delivery"),
                      "class OrderCode <<dataType>> {",
                      "class CourierId <<dataType>> {\n  value : String\n}\nclass OrderCode <<dataType>> {"),
    "V3_derivation": sub(base, "  time : DateTime\n}\nclass Delivery",
                         "  time : DateTime\n  /cashRecipient : String [0..1]\n}\nclass Delivery"),
}
for name, text in variants.items():
    f = HERE / f"{name}.puml"
    f.write_text(text, encoding="utf-8", newline="\n")
    print(f"===== {name}")
    for tool, args in (("model_evolution.py", ["diff", ROOT / "chapters/ch05/code/p54/domain_v4.puml", f]),
                       ("check_domain_model.py", [f])):
        r = subprocess.run([sys.executable, str(ROOT / "tools" / tool), *map(str, args)], capture_output=True,
                           encoding="utf-8")
        lines = r.stdout.rstrip().splitlines()
        print("\n".join(lines[1:] if tool == "model_evolution.py" else lines[-1:]))

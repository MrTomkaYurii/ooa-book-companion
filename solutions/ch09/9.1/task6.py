"""Exercise 9.1-6. Rule A6 "a class cannot be a part of two compositions" on the answers of the 9.1 pipeline."""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "chapters/ch09/code/p91"))
import check_domain_model as C  # noqa: E402
import pipeline_demo as P  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")


def a6(assocs, strict_only=True):
    """Classes that are a part of two or more compositions. The diamond `*` is on the side of the whole."""
    wholes = {}
    for left, lm, arrow, rm, right, _ in assocs:
        if arrow.startswith("*"):
            wholes.setdefault(right, []).append((left, lm))
        elif arrow.endswith("*"):
            wholes.setdefault(left, []).append((right, rm))
    return {part: w for part, w in wholes.items() if len(w) > 1}


def run(name, code):
    p = Path(tempfile.mkdtemp()) / "m.puml"
    p.write_text(P.DOMAIN.replace("Product -[hidden]", code + "\nProduct -[hidden]"), encoding="utf-8")
    _, assocs, problems = C.check(str(p))
    found = a6(assocs)
    text = "; ".join(f"{part} ← " + ", ".join(f"{w} «{m}»" for w, m in ws) for part, ws in found.items())
    print(f"{name:14} A1-A5: {len(problems)}; A6: {len(found)}  {text}")
    return len(found)


run("model v6", "")
total = 0
for f in sorted(P.RUNS.glob("*.json")):
    d = json.loads(f.read_text(encoding="utf-8"))
    if d["job"] in ("O", "Pc-1") and P.blocks(d["answer"]):
        total += run(f.stem, P.blocks(d["answer"])[0])
print("Total violations of A6 in the answers:", total)

print("\nControl example (deliberate violation):")
run("mutant", 'class PromoCode\nOrder "1" *-- "0..*" PromoCode : has >\nMerchant "1" *-- "0..*" PromoCode : issues >')

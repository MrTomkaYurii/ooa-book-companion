"""Exercise 4.2-5. A use case diagram from an LLM by the StR and SR requirements; checked by both tools.

  python solutions/ch04/4.2/llm_uc.py     - 3 runs (cache in runs/)
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from javarun import run  # noqa: E402
from llm import ask, code_block  # noqa: E402
from uc_check import parse  # noqa: E402

REQ = ROOT / "chapters/ch04/code/p42/requirements_v3.json"
spec = json.loads(REQ.read_text(encoding="utf-8"))
needs = "\n".join(f"{r['id']}: {r['text']}" for r in spec["stakeholder_requirements"])
system = "\n".join(f"{r['id']}: {r['text']}" for r in spec["system_requirements"])
PROMPT = f"""Build a UML use case diagram of a food ordering and delivery platform from the requirements.
PlantUML notation (follow it exactly):
actor "Name" as Identifier
rectangle "Delivery platform" {{
  usecase "UC1 Verb object" as UC1
  usecase "UC5 Name\\n--\\nextension points:\\npoint name" as UC5
}}
Identifier -- UC1
UC7 ..> UC3 : <<include>>
UC13 ..> UC5 : <<extend>>\\n[condition]
Answer with PlantUML only in a single ``` block.

Stakeholder requirements:
{needs}

System requirements:
{system}"""

gold = parse([ROOT / "chapters/ch04/code/p42" / f for f in ("uc_v2_client.puml", "uc_v2_seller_courier.puml")])
GOLD_ACTORS = sorted(set(gold["actors"].values()))


def norm(s):
    return re.sub(r"[^a-z]", "", s.lower())


print("Actors of the book's model: " + "; ".join(GOLD_ACTORS))
for seed in (1, 2, 3):
    rec = ask(HERE, f"uc_s{seed}", PROMPT, seed=seed)
    f = Path(tempfile.mkdtemp()) / "uc.puml"
    f.write_text(code_block(rec["content"]), encoding="utf-8")
    model = parse([f])
    actors = list(model["actors"].values())
    found = [g for g in GOLD_ACTORS if norm(g) in {norm(a) for a in actors}]
    extra = [a for a in actors if norm(a) not in {norm(g) for g in GOLD_ACTORS}]
    print(f"\n== run {seed}: actors {len(actors)}, use cases {len(model['cases'])}, associations {len(model['assoc'])}, "
          f"include {len(model['incl'])}, extend {len(model['ext'])}")
    print(f"   actors: {'; '.join(actors)}")
    print(f"   found of the book's: {len(found)} of {len(GOLD_ACTORS)}; missing: "
          + ("; ".join(g for g in GOLD_ACTORS if g not in found) or "none") + "; other: " + ("; ".join(extra) or "none"))
    code, out, err = run([ROOT / "chapters/ch04/code/p42/UseCaseModel.java"], [f.with_suffix(".uml"), f])
    lines = out.splitlines() if not code else (err.splitlines()[:3] or ["run error"])
    print("   " + "\n   ".join(x for x in lines if not x.startswith(("XMI", "Model:", "Actors "))))
    r = subprocess.run([sys.executable, str(ROOT / "tools/uc_check.py"), str(REQ), str(f)], capture_output=True,
                       encoding="utf-8")
    summary = [x for x in r.stdout.splitlines() if x.startswith(("[NO", "Summary"))]
    print("   uc_check: " + ("; ".join(summary) if summary else r.stderr.strip().splitlines()[-1]))
    for x in r.stdout.splitlines():
        if x.startswith("      ") and "refer" not in x:
            print("   " + x.strip()[:150])

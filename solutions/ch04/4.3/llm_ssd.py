"""Exercise 4.3-5. A system sequence diagram for UC2 from an LLM and a comparison with the extensions.

  python solutions/ch04/4.3/llm_ssd.py     - 3 runs (cache in runs/)

Checked by machine: PlantUML syntax, participants (at system level only actors and "System"), alt/opt/loop/break
fragments and their conditions, signs of the two extensions (3a: the provider declines, return to step 1; *a: 15 min
without confirmation, cancellation). The signs are found by keywords, so every diagram is also reviewed by hand.
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from llm import ask, code_block  # noqa: E402

JAR = Path(os.environ.get("OOA_TOOLCHAINS", ROOT.parent / "tools" / "vendor")) / "plantuml.jar"
spec = (ROOT / "chapters/ch04/code/p43/uc_specs_v2.md").read_text(encoding="utf-8")
uc2 = "# UC2" + spec.split("# UC2", 1)[1].split("\n# UC3", 1)[0]
PROMPT = """Build a system sequence diagram (SSD) in PlantUML from the use case specification.
At system level the system is a black box: the participants are only the actors of the use case and external systems and
one participant "System". Show the main scenario and all extensions with alt, opt, loop or break fragments.
Answer with PlantUML only in a single ``` block.

""" + uc2

for seed in (1, 2, 3):
    rec = ask(HERE, f"ssd_s{seed}", PROMPT, seed=seed)
    text = code_block(rec["content"])
    f = Path(tempfile.mkdtemp()) / "ssd.puml"
    f.write_text(text, encoding="utf-8")
    r = subprocess.run(["java", "-Djava.awt.headless=true", "-jar", str(JAR), "-charset", "UTF-8", "-tsvg", str(f)],
                       capture_output=True)
    declared = re.findall(r'^\s*(?:actor|participant|boundary|control|entity|database)\s+(?:"([^"]+)"|(\S+))', text, re.M)
    names = [a or b for a, b in declared]
    frags = re.findall(r"^\s*(alt|opt|loop|break|else|par)\b(.*)$", text, re.M)
    low = text.lower()
    ext3 = bool(re.search(r"declin|reject|refus", low))
    back = any(k == "loop" for k, _ in frags)
    timeout = bool(re.search(r"15\s*min", low))
    cancel = bool(re.search(r"cancel", low))
    print(f"== run {seed}: rendering {'yes' if r.returncode == 0 else 'NO'}")
    print(f"   participants: {'; '.join(names) or 'not declared explicitly'}")
    print("   fragments: " + ("; ".join(f"{k}{c.rstrip()}" for k, c in frags) or "none"))
    print(f"   3a (provider declines): mentioned {'yes' if ext3 else 'no'}; return to step 1 as loop: {'yes' if back else 'no'}")
    print(f"   *a (15 min): time mentioned {'yes' if timeout else 'no'}; cancellation {'yes' if cancel else 'no'}")
    print(text)

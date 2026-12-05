"""Exercise 3.1-6. An LLM defines a UML profile for DDD in XMI; checked with Eclipse UML2.

  python solutions/ch03/3.1/llm_profile.py     - 3 runs (cached in runs/) and the check
"""
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from javarun import run  # noqa: E402
from llm import ask, code_block  # noqa: E402

PROMPT = """Define a UML 2.5.1 profile named DDDProfile for tactical DDD in Eclipse UML2 XMI format
(a .profile.uml file, root element uml:Profile). Stereotypes:
- "AggregateRoot" extends the metaclass Class; tagged value transactionBoundary : Boolean;
- "ValueObject" extends the metaclass DataType;
- "DomainEvent" extends the metaclass Class; tagged value source : String;
- "BoundedContext" extends the metaclass Package; tagged value team : String.
Answer with XML only in a single ``` block, without explanations."""

for seed in (1, 2, 3):
    rec = ask(HERE, f"profile_s{seed}", PROMPT, seed=seed)
    f = Path(tempfile.mkdtemp()) / f"profile_s{seed}.profile.uml"
    f.write_text(code_block(rec["content"]), encoding="utf-8")
    print(f"== run {seed} ({rec['eval_count']} tokens)")
    code, out, err = run([HERE / "CheckProfile.java"], [f, HERE.parents[2] / "chapters/ch02/code/p24/out/domain_v2.uml"])
    print(out if not code else err[-600:])

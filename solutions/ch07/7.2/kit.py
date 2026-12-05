"""Common code of exercises 7.2: running the check with arbitrary models and scenarios, and mutation analysis.

The mutants and operators are taken from chapters/ch07/code/p72/contract_strength.py unchanged.
"""
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P72 = ROOT / "chapters/ch07/code/p72"
sys.path.insert(0, str(P72))
import contract_strength as cs  # noqa: E402


def run(ct, ocl, model=cs.MODEL, scenarios=None, ssds=None):
    """The set of findings (rule, file, step, message) of ssd_ext.py."""
    with tempfile.TemporaryDirectory() as td:
        report = Path(td) / "s.json"
        args = [sys.executable, "-I", HERE / "ssd_ext.py", "--model", model, "--sm", cs.SM, "--ocl", ocl,
                "--contracts", ct, "--ssd", *(ssds or cs.SSD), "--scenario", *(scenarios or cs.SCEN),
                "--json", report]
        r = subprocess.run([str(a) for a in args], capture_output=True, encoding="utf-8")
        if not report.exists():
            return {("FAILURE", "", 0, r.stderr[-300:])}
        data = json.loads(report.read_text(encoding="utf-8"))
    return {(f["rule"], f["file"], f["line"], f["message"]) for f in data["findings"]}


def analyse(ct, ocl, mutants=None, **kwargs):
    """[(operator, operation, line, description, set of rules)] — an empty set means "the mutant survived"."""
    ct = Path(ct)
    lines = ct.read_text(encoding="utf-8").split("\n")
    base = run(ct, ocl, **kwargs)
    todo = mutants if mutants is not None else cs.mutants(lines)

    def one(item):
        kind, op, line, text, mutated = item
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / ct.name
            path.write_text("\n".join(mutated), encoding="utf-8")
            new = run(path, ocl, **kwargs) - base
        return kind, op, line, text, {r for (r, *_) in new}

    with ThreadPoolExecutor(8) as pool:
        return base, list(pool.map(one, todo))


def summary(rows):
    alive = [r for r in rows if not r[4]]
    return f"mutants {len(rows)}, detected {len(rows) - len(alive)}, survived {len(alive)}", alive

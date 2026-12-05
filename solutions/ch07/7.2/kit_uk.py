"""Спільне для завдань 7.2: запуск перевірки з довільними моделлю й сценаріями та мутаційний аналіз.

Мутанти й оператори беруться з chapters/ch07/code/p72-uk/contract_strength.py без змін.
"""
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P72 = ROOT / "chapters/ch07/code/p72-uk"
sys.path.insert(0, str(P72))
import contract_strength as cs  # noqa: E402


def run(ct, ocl, model=cs.MODEL, scenarios=None, ssds=None):
    """Множина зауважень (правило, файл, крок, опис) від ssd_ext.py."""
    with tempfile.TemporaryDirectory() as td:
        report = Path(td) / "s.json"
        args = [sys.executable, "-I", HERE / "ssd_ext_uk.py", "--model", model, "--sm", cs.SM, "--ocl", ocl,
                "--contracts", ct, "--ssd", *(ssds or cs.SSD), "--scenario", *(scenarios or cs.SCEN),
                "--json", report]
        r = subprocess.run([str(a) for a in args], capture_output=True, encoding="utf-8")
        if not report.exists():
            return {("ЗБІЙ", "", 0, r.stderr[-300:])}
        data = json.loads(report.read_text(encoding="utf-8"))
    return {(f["правило"], f["файл"], f["рядок"], f["опис"]) for f in data["зауваження"]}


def analyse(ct, ocl, mutants=None, **kwargs):
    """[(оператор, операція, рядок, опис, множина правил)] — порожня множина означає «мутант вижив»."""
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
    return f"мутантів {len(rows)}, виявлено {len(rows) - len(alive)}, вижило {len(alive)}", alive

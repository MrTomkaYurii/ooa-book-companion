"""Models-as-code verification pipeline (a CI stage for a folder of PlantUML models).

Steps:
  1. Syntax of all diagrams (PlantUML -checkonly).
  2. Analysis model rules A1–A5 (check_domain_model.py).
  3. Semantic changes of the model relative to the baseline version (model_diff.py).
  4. Conformance of state machines to the transition tables in code (Python, ast).
  5. SVG rendering for documentation.

Usage:  python tools/model_ci.py <project folder>     (configuration: <folder>/ci/models.json)
Exit code: 0 — all steps passed, 1 — there are errors.
"""
import os
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
from check_domain_model import check  # noqa: E402
from model_diff import diff  # noqa: E402

PLANTUML = ["java", "-Djava.awt.headless=true", "-jar", str(Path(os.environ.get("OOA_TOOLCHAINS", TOOLS.parent.parent / "tools" / "vendor")) / "plantuml.jar"), "-charset", "UTF-8"]
TRANS_RE = re.compile(r"^\s*(\[\*\]|\S+)\s+-+>\s+(\[\*\]|\S+)\s*(?::\s*(.+))?$")


def puml_transitions(path):
    result = set()
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = TRANS_RE.match(line)
        if not m or "[*]" in (m.group(1), m.group(2)):
            continue
        event = (m.group(3) or "").split("/")[0].split("[")[0].strip()
        result.add((m.group(1), event, m.group(2)))
    return result


def code_transitions(path, table):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    values = {}
    for node in ast.walk(tree):  # Enum members: NAME = "value"
        if isinstance(node, ast.ClassDef):
            for st in node.body:
                if isinstance(st, ast.Assign) and isinstance(st.value, ast.Constant):
                    values[st.targets[0].id] = st.value.value
    result = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == table:
            for k, v in zip(node.value.keys, node.value.values):
                src, event = k.elts
                result.add((values[src.attr], event.value, values[v.attr]))
    return result


def step(no, title, ok, lines):
    print(f"[{'OK ' if ok else 'FAIL'}] {no}. {title}")
    for line in lines:
        print(f"      {line}")
    return ok


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    root = Path(sys.argv[1])
    cfg = json.loads((root / "ci" / "models.json").read_text(encoding="utf-8"))
    models = sorted((root / cfg["models_dir"]).glob("*.puml"))
    results = []

    r = subprocess.run(PLANTUML + ["-checkonly"] + [str(m) for m in models], capture_output=True, text=True)
    results.append(step(1, f"Diagram syntax, files: {len(models)}", r.returncode == 0,
                        [] if r.returncode == 0 else r.stderr.strip().splitlines()[:5]))

    classes, assocs, problems = check(root / cfg["domain"])
    results.append(step(2, f"Rules A1–A5 for {cfg['domain']}: classifiers {len(classes)}, "
                           f"associations {len(assocs)}", not problems,
                        [f"{code}: {text}" for code, text in problems]))

    changes = diff(root / cfg["baseline"], root / cfg["domain"])
    breaking = [c for c in changes if c[0] == "BREAKING"]
    results.append(step(3, f"Model changes relative to {cfg['baseline']}: {len(changes)}", not breaking,
                        [f"[{lvl}] {text}" for lvl, text in changes]))

    for sm in cfg["state_machines"]:
        model, code = puml_transitions(root / sm["model"]), code_transitions(root / sm["code"], sm["table"])
        lines = [f"transitions in the model: {len(model)}; in code: {len(code)}"]
        lines += [f"only in code:  {s} --{e}--> {t}" for s, e, t in sorted(code - model)]
        lines += [f"only in model: {s} --{e}--> {t}" for s, e, t in sorted(model - code)]
        results.append(step(4, f"State machine {sm['model']} ↔ {sm['code']}:{sm['table']}", model == code, lines))

    out = root / cfg["render_dir"]
    r = subprocess.run(PLANTUML + ["-tsvg", "-o", str(out.resolve())] + [str(m) for m in models],
                       capture_output=True, text=True)
    results.append(step(5, f"SVG rendering to {cfg["render_dir"]}, files: {len(list(out.glob("*.svg")))}",
                        r.returncode == 0, []))

    failed = results.count(False)
    print(f"Summary: steps {len(results)}, failed {failed} → "
          f"{'merge blocked' if failed else 'ready to merge'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

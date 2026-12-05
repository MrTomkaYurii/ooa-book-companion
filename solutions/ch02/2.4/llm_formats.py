"""Exercise 2.4-6. Which model format an LLM generates most reliably: PlantUML, Mermaid or XMI.

  python solutions/ch02/2.4/llm_formats.py run     - 9 requests to a local qwen3:14b (3 formats x 3 seeds), cache in runs/
  python solutions/ch02/2.4/llm_formats.py eval    - check of the saved answers (the model is not needed)

All formats get the same textual description generated from the reference domain_v2.puml, so differences are explained
by the format and not by knowledge of the domain. Checks:
  syntax: PlantUML -checkonly; Mermaid CLI (rendering to SVG); reading XMI with the Eclipse UML2 library;
  metamodel, for XMI: constructs unknown to UML (Eclipse UML2 silently postpones them), unresolved references and
  Diagnostician remarks; an association counts only if it has at least two ends;
  completeness: share of the classifiers, attributes and literals of the reference and the number of associations.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from puml_convert import elements  # noqa: E402

RUNS = HERE / "runs"
GOLD = elements(ROOT / "chapters/ch02/code/p23/models/domain_v2.puml")
TOOLS = Path(os.environ.get("OOA_TOOLCHAINS", ROOT.parent / "tools" / "vendor"))
LLM, OLLAMA = "qwen3:14b", "http://localhost:11434/api/chat"
FORMATS = {
    "plantuml": ("PlantUML (class diagram, from @startuml to @enduml)", "puml"),
    "mermaid": ("Mermaid (classDiagram)", "mmd"),
    "xmi": ("XMI 2.5.1 in the Eclipse UML2 format (a .uml file for Papyrus, root element uml:Model)", "uml"),
}
SEEDS = (1, 2, 3)


def description():
    out = ["Classifiers, attributes (type, multiplicity) and literals:"]
    for e in GOLD:
        if e[0] == "C":
            kind = {"enum": "enumeration", "dataType": "data type"}.get(e[2], "class")
            items = []
            for x in GOLD:
                if x[0] == "A" and x[1] == e[1]:
                    up = "*" if x[5] == -1 else x[5]
                    items.append(f"{x[2]} : {x[3]} [{x[4]}..{up}]" + (" (derived)" if x[6] else ""))
                if x[0] == "L" and x[1] == e[1]:
                    items.append(x[2])
            out.append(f"- {kind} {e[1]}: " + ("; ".join(items) or "no attributes"))
    out.append("Associations (left: multiplicity at the first class, right: at the second):")
    for e in GOLD:
        if e[0] == "S":
            comp = " (composition, the whole is the first class)" if e[3].startswith("*") else ""
            out.append(f"- "{e[6]}": {e[1]} [{e[2]}] - [{e[4]}] {e[5]}{comp}")
    return "\n".join(out)


def prompt(fmt):
    return (f"Write the domain model below in the format: {FORMATS[fmt][0]}. "
            "Carry over all elements, add nothing. Answer with code only in a single ``` block, without explanations.\n\n"
            + description())


def run():
    RUNS.mkdir(exist_ok=True)
    (HERE / "llm_prompt.txt").write_text(prompt("plantuml"), encoding="utf-8")
    for seed in SEEDS:
        for fmt in FORMATS:
            f = RUNS / f"{fmt}_s{seed}.json"
            if f.exists():
                continue
            body = json.dumps({"model": LLM, "think": False, "stream": False,
                               "messages": [{"role": "user", "content": prompt(fmt)}],
                               "options": {"temperature": 0.4, "seed": seed, "num_predict": 12000,
                                           "num_ctx": 16384}}).encode()
            t0 = time.time()
            req = urllib.request.Request(OLLAMA, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=3600) as r:
                a = json.load(r)
            rec = {"model": LLM, "format": fmt, "seed": seed, "temperature": 0.4,
                   "content": a["message"]["content"], "done_reason": a.get("done_reason"),
                   "eval_count": a.get("eval_count"), "seconds": round(time.time() - t0, 1)}
            f.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"{f.name}: {rec['eval_count']} tokens, {rec['seconds']} s, {rec['done_reason']}", flush=True)


def code_of(text):
    m = re.search(r"```[A-Za-z]*[ \t]*\r?\n(.*?)```", text, re.S)
    return (m.group(1) if m else text).strip() + "\n"


def parse_plantuml(path):
    # visibility marks (+name) are not part of the attribute name
    els = [(e[0], e[1], e[2].lstrip("+-#~"), *e[3:]) if e[0] == "A" else e for e in elements(path)]
    return ({e[1] for e in els if e[0] == "C"}, {(e[1], e[2]) for e in els if e[0] == "A"},
            {(e[1], e[2]) for e in els if e[0] == "L"}, sum(e[0] == "S" for e in els))


def parse_mermaid(text):
    classes, attrs, lits, assocs, cur = set(), set(), set(), 0, None
    enums = {e[1] for e in GOLD if e[0] == "C" and e[2] == "enum"}
    for line in text.splitlines():
        s = line.strip()
        m = re.match(r"class\s+([^\s\[{:]+)", s)
        if m:
            classes.add(m.group(1))
            cur = m.group(1) if s.endswith("{") else None
            continue
        if s == "}":
            cur = None
        elif cur and s and not s.startswith("<<"):
            if cur in enums:
                lits.add((cur, s.lstrip("+-#~ ")))
            else:
                a = re.match(r"[+\-#~]?\s*/?([^\s:]+)\s*:", s)
                if a:
                    attrs.add((cur, a.group(1)))
        elif re.search(r"(--|\.\.)", s) and not s.startswith(("%%", "classDiagram")):
            assocs += 1
    return classes, attrs, lits, assocs


MERMAID_ASSOC = re.compile(r'^\s*(\S+)\s+"([^"]+)"\s+(\*--|--\*|--)\s+"([^"]+)"\s+([^\s:]+)')


def link(left, m1, arrow, m2, right):
    """An association regardless of writing order: ends with multiplicities and the mark of the whole in a composition."""
    return frozenset({(left, m1, arrow.startswith("*")), (right, m2, arrow.endswith("*"))})


def exact_links(fmt, path):
    if fmt == "plantuml":
        found = {link(*e[1:6]) for e in elements(path) if e[0] == "S"}
    else:
        found = {link(*m.groups()) for m in map(MERMAID_ASSOC.match, path.read_text(encoding="utf-8").splitlines()) if m}
    gold = {link(*e[1:6]) for e in GOLD if e[0] == "S"}
    return f"{len(gold & found)}/{len(gold)}"


def completeness(classes, attrs, lits, assocs):
    gc = {e[1] for e in GOLD if e[0] == "C"}
    ga = {(e[1], e[2]) for e in GOLD if e[0] == "A"}
    gl = {(e[1], e[2]) for e in GOLD if e[0] == "L"}
    gs = sum(e[0] == "S" for e in GOLD)
    return (f"{len(gc & classes)}/{len(gc)}", f"{len(ga & attrs)}/{len(ga)}", f"{len(gl & lits)}/{len(gl)}",
            f"{assocs}/{gs}")


def evaluate():
    work = Path(tempfile.mkdtemp(prefix="llmfmt_"))
    plug = TOOLS / "papyrus/Papyrus/plugins"
    pre = ["org.eclipse.uml2.uml_", "org.eclipse.uml2.uml.resources_", "org.eclipse.uml2.common_",
           "org.eclipse.uml2.types_", "org.eclipse.emf.ecore_", "org.eclipse.emf.common_",
           "org.eclipse.emf.ecore.xmi_", "org.eclipse.emf.mapping.ecore2xml_", "org.eclipse.uml2.uml.profile.standard_"]
    cp = os.pathsep.join(str(next(p for p in plug.glob(x + "*.jar") if ".source_" not in p.name)) for x in pre)
    ecj = next(plug.glob("org.eclipse.jdt.core.compiler.batch_*.jar"))
    env = dict(os.environ, JAVA_TOOL_OPTIONS="-Dfile.encoding=UTF-8 -Dstdout.encoding=UTF-8")
    r = subprocess.run(["java", "-jar", str(ecj), "--release", "21", "-encoding", "UTF-8", "-nowarn", "-cp", cp,
                        "-d", str(work / "bin"), str(HERE / "ValidateXmi.java")], capture_output=True, env=env)
    if r.returncode:
        sys.exit(r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace"))
    print(f"{'run':<16}{'syntax':<11}{'XMI: unk./unres./remarks':<26}{'classif':>8}{'attr.':>8}{'liter.':>8}{'assoc.':>7}")
    notes = []
    for f in sorted(RUNS.glob("*.json")):
        rec = json.loads(f.read_text(encoding="utf-8"))
        fmt = rec["format"]
        src = work / f"{f.stem}.{FORMATS[fmt][1]}"
        src.write_text(code_of(rec["content"]), encoding="utf-8")
        meta, parsed = "not checked", None
        if fmt == "plantuml":
            r = subprocess.run(["java", "-jar", str(TOOLS / "plantuml.jar"), "-charset", "UTF-8", "-checkonly", str(src)],
                               capture_output=True)
            ok = r.returncode == 0
            parsed = parse_plantuml(src)
            if not ok:
                notes.append(f"{f.stem}: {r.stderr.decode('utf-8', 'replace').strip()[:200]}")
        elif fmt == "mermaid":
            m = TOOLS / "mermaid"
            r = subprocess.run(["node", str(m / "node_modules/@mermaid-js/mermaid-cli/src/cli.js"), "-p",
                                str(m / "puppeteer.json"), "-i", str(src), "-o", str(work / f"{f.stem}.svg")],
                               capture_output=True)
            ok = r.returncode == 0 and (work / f"{f.stem}.svg").exists()
            parsed = parse_mermaid(src.read_text(encoding="utf-8"))
            if not ok:
                err = r.stderr.decode("utf-8", "replace").strip().splitlines()
                notes.append(f"{f.stem}: " + " | ".join(err[:4])[:300])
        else:
            r = subprocess.run(["java", "-cp", cp + os.pathsep + str(work / "bin"), "ValidateXmi", str(src)],
                               capture_output=True, env=env)
            rows = [x.split("\t") for x in r.stdout.decode("utf-8", "replace").splitlines()]
            info = {x[0]: x[1:] for x in rows if x[0] in ("LOAD", "ROOT", "UNKNOWN", "UNRESOLVED", "PROBLEMS")}
            ok = info.get("LOAD", ["fail"])[0] == "ok" and info.get("ROOT", ["fail"])[0] == "ok"
            if ok:
                meta = f"{info['UNKNOWN'][0]}/{info['UNRESOLVED'][0]}/{info['PROBLEMS'][0]}"
                parsed = ({x[1] for x in rows if x[0] == "C"}, {(x[1], x[2]) for x in rows if x[0] == "P"},
                          set(), sum(x[0] == "A" and int(x[1]) >= 2 for x in rows))
                lit_names = {x[1] for x in rows if x[0] == "L"}
                parsed = (parsed[0], parsed[1],
                          {(e[1], e[2]) for e in GOLD if e[0] == "L" and e[2] in lit_names}, parsed[3])
                typed = sum(x[0] == "P" and x[3] == "typed" for x in rows)
                total = sum(x[0] == "P" for x in rows)
                notes.append(f"{f.stem}: attributes with a resolved type {typed}/{total}")
            msgs = [x[-1] for x in rows if x[0] == "MSG" or (x[0] == "LOAD" and x[1] == "fail")]
            notes += [f"{f.stem}: {m}" for m in msgs[:3]]
        cols = completeness(*parsed) if parsed and ok else ("—",) * 4
        cut = " (cut off by the token limit)" if rec.get("done_reason") == "length" else ""
        if fmt != "xmi" and ok:
            notes.append(f"{f.stem}: associations with correct ends, multiplicities and composition {exact_links(fmt, src)}")
        print(f"{f.stem:<16}{'yes' if ok else 'NO':<11}{meta:<26}{cols[0]:>8}{cols[1]:>8}{cols[2]:>8}{cols[3]:>7}{cut}")
    print("\nMessages of the checks:")
    print("\n".join("  " + n for n in notes) or "  none")
    print("\nMean answer size, tokens:")
    for fmt in FORMATS:
        n = [json.loads(f.read_text(encoding="utf-8"))["eval_count"] for f in RUNS.glob(fmt + "_*.json")]
        if n:
            print(f"  {fmt:<10}{sum(n) / len(n):8.0f}")


if __name__ == "__main__":
    {"run": run, "eval": evaluate}[sys.argv[1]]()

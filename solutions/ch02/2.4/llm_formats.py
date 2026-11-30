"""Завдання 2.4-6. Який формат моделі LLM генерує найнадійніше: PlantUML, Mermaid чи XMI.

  python solutions/ch02/2.4/llm_formats.py run     — 9 запитів до локальної qwen3:14b (3 формати × 3 seed), кеш у runs/
  python solutions/ch02/2.4/llm_formats.py eval    — перевірка збережених відповідей (модель не потрібна)

Усі формати отримують той самий текстовий опис, згенерований з еталона domain_v2.puml, тому відмінності
пояснюються форматом, а не знанням предметної області. Перевірки:
  синтаксис — PlantUML -checkonly; Mermaid CLI (рендеринг у SVG); читання XMI бібліотекою Eclipse UML2;
  метамодель — для XMI: невідомі для UML конструкції (Eclipse UML2 мовчки відкладає їх), нерозвʼязані
  посилання й зауваження Diagnostician; асоціація зараховується, лише якщо має щонайменше два кінці;
  повнота — частка класифікаторів, атрибутів і літералів еталона та кількість асоціацій.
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

ТУТ = Path(__file__).resolve().parent
КОРІНЬ = ТУТ.parents[2]
sys.path.insert(0, str(КОРІНЬ / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from puml_convert import elements  # noqa: E402

RUNS = ТУТ / "runs"
GOLD = elements(КОРІНЬ / "chapters/ch02/code/p23/models/domain_v2.puml")
TOOLS = Path(os.environ.get("OOA_TOOLCHAINS", КОРІНЬ.parent / "tools" / "vendor"))
LLM, OLLAMA = "qwen3:14b", "http://localhost:11434/api/chat"
FORMATS = {
    "plantuml": ("PlantUML (діаграма класів, від @startuml до @enduml)", "puml"),
    "mermaid": ("Mermaid (classDiagram)", "mmd"),
    "xmi": ("XMI 2.5.1 у форматі Eclipse UML2 (файл .uml для Papyrus, кореневий елемент uml:Model)", "uml"),
}
SEEDS = (1, 2, 3)


def description():
    out = ["Класифікатори, атрибути (тип, кратність) і літерали:"]
    for e in GOLD:
        if e[0] == "C":
            kind = {"enum": "перелік", "dataType": "тип даних"}.get(e[2], "клас")
            items = []
            for x in GOLD:
                if x[0] == "A" and x[1] == e[1]:
                    up = "*" if x[5] == -1 else x[5]
                    items.append(f"{x[2]} : {x[3]} [{x[4]}..{up}]" + (" (похідний)" if x[6] else ""))
                if x[0] == "L" and x[1] == e[1]:
                    items.append(x[2])
            out.append(f"- {kind} {e[1]}: " + ("; ".join(items) or "без атрибутів"))
    out.append("Асоціації (ліворуч — кратність біля першого класу, праворуч — біля другого):")
    for e in GOLD:
        if e[0] == "S":
            comp = " (композиція, ціле — перший клас)" if e[3].startswith("*") else ""
            out.append(f"- «{e[6]}»: {e[1]} [{e[2]}] — [{e[4]}] {e[5]}{comp}")
    return "\n".join(out)


def prompt(fmt):
    return (f"Запиши наведену модель предметної області у форматі: {FORMATS[fmt][0]}. "
            "Перенеси всі елементи, нічого не додавай. Відповідь — лише код в одному блоці ```, без пояснень.\n\n"
            + description())


def run():
    RUNS.mkdir(exist_ok=True)
    (ТУТ / "llm_prompt.txt").write_text(prompt("plantuml"), encoding="utf-8")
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
            print(f"{f.name}: {rec['eval_count']} токенів, {rec['seconds']} с, {rec['done_reason']}", flush=True)


def code_of(text):
    m = re.search(r"```[A-Za-z]*[ \t]*\r?\n(.*?)```", text, re.S)
    return (m.group(1) if m else text).strip() + "\n"


def parse_plantuml(path):
    # позначки видимості (+імʼя) — не частина імені атрибута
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
    """Асоціація без урахування порядку запису: кінці з кратностями й позначкою цілого в композиції."""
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
                        "-d", str(work / "bin"), str(ТУТ / "ValidateXmi.java")], capture_output=True, env=env)
    if r.returncode:
        sys.exit(r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace"))
    print(f"{'прогін':<16}{'синтаксис':<11}{'XMI: нев./нерозв./зауваж.':<26}{'класиф.':>8}{'атриб.':>8}{'літер.':>8}{'асоц.':>7}")
    notes = []
    for f in sorted(RUNS.glob("*.json")):
        rec = json.loads(f.read_text(encoding="utf-8"))
        fmt = rec["format"]
        src = work / f"{f.stem}.{FORMATS[fmt][1]}"
        src.write_text(code_of(rec["content"]), encoding="utf-8")
        meta, parsed = "не перевірялась", None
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
                notes.append(f"{f.stem}: атрибутів із розвʼязаним типом {typed}/{total}")
            msgs = [x[-1] for x in rows if x[0] == "MSG" or (x[0] == "LOAD" and x[1] == "fail")]
            notes += [f"{f.stem}: {m}" for m in msgs[:3]]
        cols = completeness(*parsed) if parsed and ok else ("—",) * 4
        cut = " (обрізано за лімітом токенів)" if rec.get("done_reason") == "length" else ""
        if fmt != "xmi" and ok:
            notes.append(f"{f.stem}: асоціацій з правильними кінцями, кратностями й композицією {exact_links(fmt, src)}")
        print(f"{f.stem:<16}{'так' if ok else 'НІ':<11}{meta:<26}{cols[0]:>8}{cols[1]:>8}{cols[2]:>8}{cols[3]:>7}{cut}")
    print("\nПовідомлення перевірок:")
    print("\n".join("  " + n for n in notes) or "  немає")
    print("\nСередній обсяг відповіді, токенів:")
    for fmt in FORMATS:
        n = [json.loads(f.read_text(encoding="utf-8"))["eval_count"] for f in RUNS.glob(fmt + "_*.json")]
        if n:
            print(f"  {fmt:<10}{sum(n) / len(n):8.0f}")


if __name__ == "__main__":
    {"run": run, "eval": evaluate}[sys.argv[1]]()

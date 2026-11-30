"""Підрозділ 2.4. Експеримент взаємодії інструментів: одна модель предметної області (версії 1 і 2)
у трьох форматах — PlantUML, Mermaid, XMI (Eclipse UML2 / Papyrus).

Запуск з кореня проєкту:  python chapters/ch02/code/p24/run_interop.py
"""
import difflib
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ТУТ = Path(__file__).resolve().parent
КОРІНЬ = ТУТ.parents[3]
sys.path.insert(0, str(КОРІНЬ / "tools"))
from model_diff import diff  # noqa: E402
from puml_convert import to_mermaid, to_tsv  # noqa: E402

PLUG = Path(os.environ.get("OOA_TOOLCHAINS", КОРІНЬ.parent / "tools" / "vendor")) / "papyrus/Papyrus/plugins"
ПРЕФІКСИ = ["org.eclipse.uml2.uml_", "org.eclipse.uml2.uml.resources_", "org.eclipse.uml2.common_",
            "org.eclipse.uml2.types_", "org.eclipse.emf.ecore_", "org.eclipse.emf.common_",
            "org.eclipse.emf.ecore.xmi_", "org.eclipse.emf.mapping.ecore2xml_", "org.eclipse.uml2.uml.profile.standard_", "org.eclipse.emf.compare_", "com.google.guava_",
            "com.google.guava.failureaccess_", "org.apache.log4j_"]
CP = os.pathsep.join(str(next(p for p in PLUG.glob(pr + "*.jar") if ".source_" not in p.name)) for pr in ПРЕФІКСИ)
ECJ = next(PLUG.glob("org.eclipse.jdt.core.compiler.batch_*.jar"))
BIN = Path(tempfile.gettempdir()) / "lambert_p24"
BIN.mkdir(exist_ok=True)
ENV = dict(os.environ, JAVA_TOOL_OPTIONS="-Dfile.encoding=UTF-8 -Dstdout.encoding=UTF-8")
OUT = ТУТ / "out"
OUT.mkdir(exist_ok=True)
MODELS = КОРІНЬ / "chapters/ch02/code/p23/models"
PLANTUML = ["java", "-Djava.awt.headless=true", "-jar", str(Path(os.environ.get("OOA_TOOLCHAINS", КОРІНЬ.parent / "tools" / "vendor")) / "plantuml.jar"), "-charset", "UTF-8"]
MMDC = ["node", str(Path(os.environ.get("OOA_TOOLCHAINS", КОРІНЬ.parent / "tools" / "vendor")) / "mermaid/node_modules/@mermaid-js/mermaid-cli/src/cli.js"),
        "-p", str(Path(os.environ.get("OOA_TOOLCHAINS", КОРІНЬ.parent / "tools" / "vendor")) / "mermaid/puppeteer.json"), "-t", "neutral", "-s", "2"]

r = subprocess.run(["java", "-jar", str(ECJ), "--release", "21", "-encoding", "UTF-8", "-nowarn", "-cp", CP,
                    "-d", str(BIN), str(ТУТ / "PumlToXmi.java"), str(ТУТ / "XmiEdit.java"), str(ТУТ / "XmiCompare.java")], capture_output=True, env=ENV)
if r.returncode:
    sys.exit(r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace"))

files = {}
for v in ("v1", "v2"):
    src = MODELS / f"domain_{v}.puml"
    files[("PlantUML", v)] = src
    (OUT / f"domain_{v}.tsv").write_text(to_tsv(src), encoding="utf-8")
    (OUT / f"domain_{v}.mmd").write_text(to_mermaid(src), encoding="utf-8")
    files[("Mermaid", v)] = OUT / f"domain_{v}.mmd"
    print(f"== Версія {v}: PlantUML → XMI (Eclipse UML2) → PlantUML")
    r = subprocess.run(["java", "-cp", CP + os.pathsep + str(BIN), "PumlToXmi", str(OUT / f"domain_{v}.tsv"),
                        str(OUT / f"domain_{v}.uml"), str(OUT / f"domain_{v}_roundtrip.puml")],
                       capture_output=True, env=ENV)
    print(r.stdout.decode("utf-8", "replace").rstrip())
    if r.returncode:
        sys.exit(r.stderr.decode("utf-8", "replace"))
    files[("XMI (UML2)", v)] = OUT / f"domain_{v}.uml"
    loss = diff(src, OUT / f"domain_{v}_roundtrip.puml")
    print(f"5. Семантичні відмінності «оригінал → зворотне перетворення»: {len(loss)}")
    for lvl, text in loss:
        print(f"   [{lvl}] {text}")

r = subprocess.run(["java", "-cp", CP + os.pathsep + str(BIN), "XmiEdit", str(OUT / "domain_v1.uml"),
                    str(OUT / "domain_v2_incremental.uml")], capture_output=True, env=ENV)
print("== " + r.stdout.decode("utf-8", "replace").strip())
files[("XMI (редаг.)", "v1")] = OUT / "domain_v1.uml"
files[("XMI (редаг.)", "v2")] = OUT / "domain_v2_incremental.uml"
for new in ("domain_v2_incremental.uml", "domain_v2.uml"):
    r = subprocess.run(["java", "-cp", CP + os.pathsep + str(BIN), "XmiCompare", str(OUT / "domain_v1.uml"),
                        str(OUT / new)], capture_output=True, env=ENV)
    print("== " + r.stdout.decode("utf-8", "replace").rstrip())
    if r.returncode:
        print(r.stderr.decode("utf-8", "replace")[-1500:])
print("== Розмір форматів і локальність змін v1 → v2")
print(f"{'Формат':<14}{'рядків v1':>10}{'байтів v1':>11}{'рядків v2':>10}{'змінено рядків':>16}")
for fmt in ("PlantUML", "Mermaid", "XMI (UML2)", "XMI (редаг.)"):
    a = files[(fmt, "v1")].read_text(encoding="utf-8").splitlines()
    b = files[(fmt, "v2")].read_text(encoding="utf-8").splitlines()
    changed = sum(1 for l in difflib.unified_diff(a, b, lineterm="", n=0)
                  if l[:1] in "+-" and not l.startswith(("+++", "---")))
    size = files[(fmt, "v1")].stat().st_size
    print(f"{fmt:<14}{len(a):>10}{size:>11}{len(b):>10}{changed:>16}")

print("== Рендеринг версії 2 (секунд, один запуск)")
t0 = time.perf_counter()
subprocess.run(PLANTUML + ["-tpng", "-o", str(OUT), str(MODELS / "domain_v2.puml")], capture_output=True)
t1 = time.perf_counter()
subprocess.run(MMDC + ["-i", str(OUT / "domain_v2.mmd"), "-o", str(OUT / "domain_v2_mermaid.png")],
               capture_output=True)
t2 = time.perf_counter()
print(f"PlantUML: {t1 - t0:.1f}; Mermaid CLI: {t2 - t1:.1f}")

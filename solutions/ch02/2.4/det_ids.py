"""Завдання 2.4-2. Вимірювання локальності змін XMI з випадковими (PumlToXmi) і детермінованими (PumlToXmiDet) xmi:id.

  python solutions/ch02/2.4/det_ids.py

Сценарії: (а) повторне генерування тієї самої версії v2; (б) v1 → v2 (як рис. 2.19, б);
(в) v2 → v2 з перейменованим атрибутом Продавець.мінімальнаСума → мінімальнаСумаЗамовлення;
(г) v2 → v2 з перейменованим класом Продавець → Постачальник.
Для кожного: кількість змінених рядків XMI і кількість відмінностей EMF Compare.
"""
import difflib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ТУТ = Path(__file__).resolve().parent
КОРІНЬ = ТУТ.parents[2]
P24 = КОРІНЬ / "chapters/ch02/code/p24"
MODELS = КОРІНЬ / "chapters/ch02/code/p23/models"
sys.path.insert(0, str(КОРІНЬ / "tools"))
from puml_convert import to_tsv  # noqa: E402

PLUG = Path(os.environ.get("OOA_TOOLCHAINS", КОРІНЬ.parent / "tools" / "vendor")) / "papyrus/Papyrus/plugins"
ПРЕФІКСИ = ["org.eclipse.uml2.uml_", "org.eclipse.uml2.uml.resources_", "org.eclipse.uml2.common_",
            "org.eclipse.uml2.types_", "org.eclipse.emf.ecore_", "org.eclipse.emf.common_",
            "org.eclipse.emf.ecore.xmi_", "org.eclipse.emf.mapping.ecore2xml_", "org.eclipse.uml2.uml.profile.standard_",
            "org.eclipse.emf.compare_", "com.google.guava_", "com.google.guava.failureaccess_", "org.apache.log4j_"]
CP = os.pathsep.join(str(next(p for p in PLUG.glob(pr + "*.jar") if ".source_" not in p.name)) for pr in ПРЕФІКСИ)
ECJ = next(PLUG.glob("org.eclipse.jdt.core.compiler.batch_*.jar"))
ENV = dict(os.environ, JAVA_TOOL_OPTIONS="-Dfile.encoding=UTF-8 -Dstdout.encoding=UTF-8")
W = Path(tempfile.mkdtemp(prefix="detids_"))
BIN = W / "bin"

r = subprocess.run(["java", "-jar", str(ECJ), "--release", "21", "-encoding", "UTF-8", "-nowarn", "-cp", CP, "-d", str(BIN),
                    str(P24 / "PumlToXmi.java"), str(ТУТ / "PumlToXmiDet.java"), str(P24 / "XmiCompare.java")],
                   capture_output=True, env=ENV)
if r.returncode:
    sys.exit(r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace"))

# модель з перейменованим атрибутом
v2 = (MODELS / "domain_v2.puml").read_text(encoding="utf-8")
(W / "domain_v2r.puml").write_text(v2.replace("  мінімальнаСума : Гроші", "  мінімальнаСумаЗамовлення : Гроші"), encoding="utf-8")
# перейменований клас: усі входження імені (оголошення й асоціації)
(W / "domain_v2k.puml").write_text(v2.replace("Продавець", "Постачальник"), encoding="utf-8")
SRC = {"v1": MODELS / "domain_v1.puml", "v2": MODELS / "domain_v2.puml", "v2r": W / "domain_v2r.puml", "v2k": W / "domain_v2k.puml"}


def gen(tool, v, tag):
    tsv = W / f"{v}.tsv"
    tsv.write_text(to_tsv(SRC[v]), encoding="utf-8")
    out = W / f"{tool}_{v}_{tag}.uml"
    r = subprocess.run(["java", "-cp", CP + os.pathsep + str(BIN), tool, str(tsv), str(out), str(W / "rt.puml")],
                       capture_output=True, env=ENV)
    if r.returncode:
        sys.exit(r.stderr.decode("utf-8", "replace"))
    return out


def рядків(a, b):
    la, lb = a.read_text(encoding="utf-8").splitlines(), b.read_text(encoding="utf-8").splitlines()
    return sum(1 for l in difflib.unified_diff(la, lb, lineterm="", n=0) if l[:1] in "+-" and not l.startswith(("+++", "---")))


def emf(a, b):
    r = subprocess.run(["java", "-cp", CP + os.pathsep + str(BIN), "XmiCompare", str(a), str(b)], capture_output=True, env=ENV)
    t = r.stdout.decode("utf-8", "replace").replace(chr(13), "")
    m = re.search(r"відмінностей (\d+)", t)
    kinds = re.findall(r"^\s+(\w+ \w+)\s+(\d+)$", t, re.M)
    return (int(m.group(1)) if m else -1), ", ".join(f"{k} {n}" for k, n in kinds)


print(f"{'Сценарій':<42}{'xmi:id':<16}{'рядків змінено':>15}{'EMF Compare':>13}  види відмінностей")
for назва, a, b in (("(а) повторне генерування v2", ("v2", "1"), ("v2", "2")),
                    ("(б) v1 → v2 (рис. 2.19, б)", ("v1", "1"), ("v2", "1")),
                    ("(в) v2 → перейменовано мінімальнаСума", ("v2", "1"), ("v2r", "1")),
                    ("(г) v2 → клас Продавець перейменовано", ("v2", "1"), ("v2k", "1"))):
    for tool, label in (("PumlToXmi", "випадкові"), ("PumlToXmiDet", "детерміновані")):
        fa, fb = gen(tool, *a), gen(tool, *b)
        n, kinds = emf(fa, fb)
        print(f"{назва:<42}{label:<16}{рядків(fa, fb):>15}{n:>13}  {kinds}")

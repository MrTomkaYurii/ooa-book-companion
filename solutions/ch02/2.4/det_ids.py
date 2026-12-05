"""Exercise 2.4-2. Measure the locality of XMI changes with random (PumlToXmi) and deterministic (PumlToXmiDet) xmi:id.

  python solutions/ch02/2.4/det_ids.py

Scenarios: (a) regeneration of the same version v2; (b) v1 → v2 (as Fig. 2.19, b);
(c) v2 → v2 with the renamed attribute Merchant.minOrder → minOrderAmount;
(d) v2 → v2 with the renamed class Merchant → Supplier.
For each: the number of changed XMI lines and the number of EMF Compare differences.
"""
import difflib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P24 = ROOT / "chapters/ch02/code/p24"
MODELS = ROOT / "chapters/ch02/code/p23/models"
sys.path.insert(0, str(ROOT / "tools"))
from puml_convert import to_tsv  # noqa: E402

PLUG = Path(os.environ.get("OOA_TOOLCHAINS", ROOT.parent / "tools" / "vendor")) / "papyrus/Papyrus/plugins"
PREFIXES = ["org.eclipse.uml2.uml_", "org.eclipse.uml2.uml.resources_", "org.eclipse.uml2.common_",
            "org.eclipse.uml2.types_", "org.eclipse.emf.ecore_", "org.eclipse.emf.common_",
            "org.eclipse.emf.ecore.xmi_", "org.eclipse.emf.mapping.ecore2xml_", "org.eclipse.uml2.uml.profile.standard_",
            "org.eclipse.emf.compare_", "com.google.guava_", "com.google.guava.failureaccess_", "org.apache.log4j_"]
CP = os.pathsep.join(str(next(p for p in PLUG.glob(pr + "*.jar") if ".source_" not in p.name)) for pr in PREFIXES)
ECJ = next(PLUG.glob("org.eclipse.jdt.core.compiler.batch_*.jar"))
ENV = dict(os.environ, JAVA_TOOL_OPTIONS="-Dfile.encoding=UTF-8 -Dstdout.encoding=UTF-8")
W = Path(tempfile.mkdtemp(prefix="detids_"))
BIN = W / "bin"

r = subprocess.run(["java", "-jar", str(ECJ), "--release", "21", "-encoding", "UTF-8", "-nowarn", "-cp", CP, "-d", str(BIN),
                    str(P24 / "PumlToXmi.java"), str(HERE / "PumlToXmiDet.java"), str(P24 / "XmiCompare.java")],
                   capture_output=True, env=ENV)
if r.returncode:
    sys.exit(r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace"))

# the model with a renamed attribute
v2 = (MODELS / "domain_v2.puml").read_text(encoding="utf-8")
(W / "domain_v2r.puml").write_text(v2.replace("  minOrder : Money", "  minOrderAmount : Money"), encoding="utf-8")
# a renamed class: all occurrences of the name (declaration and associations)
(W / "domain_v2k.puml").write_text(v2.replace("Merchant", "Supplier"), encoding="utf-8")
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


def changed(a, b):
    la, lb = a.read_text(encoding="utf-8").splitlines(), b.read_text(encoding="utf-8").splitlines()
    return sum(1 for l in difflib.unified_diff(la, lb, lineterm="", n=0) if l[:1] in "+-" and not l.startswith(("+++", "---")))


def emf(a, b):
    r = subprocess.run(["java", "-cp", CP + os.pathsep + str(BIN), "XmiCompare", str(a), str(b)], capture_output=True, env=ENV)
    t = r.stdout.decode("utf-8", "replace").replace(chr(13), "")
    m = re.search(r"differences (\d+)", t)
    kinds = re.findall(r"^\s+(\w+ \w+)\s+(\d+)$", t, re.M)
    return (int(m.group(1)) if m else -1), ", ".join(f"{k} {n}" for k, n in kinds)


print(f"{'Scenario':<42}{'xmi:id':<16}{'lines changed':>15}{'EMF Compare':>13}  difference kinds")
for name, a, b in (("(a) regeneration of v2", ("v2", "1"), ("v2", "2")),
                    ("(b) v1 → v2 (Fig. 2.19, b)", ("v1", "1"), ("v2", "1")),
                    ("(c) v2 → minOrder renamed", ("v2", "1"), ("v2r", "1")),
                    ("(d) v2 → class Merchant renamed", ("v2", "1"), ("v2k", "1"))):
    for tool, label in (("PumlToXmi", "random"), ("PumlToXmiDet", "deterministic")):
        fa, fb = gen(tool, *a), gen(tool, *b)
        n, kinds = emf(fa, fb)
        print(f"{name:<42}{label:<16}{changed(fa, fb):>15}{n:>13}  {kinds}")

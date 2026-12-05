"""Section 7.1 (a copy of run_meta.py from section 3.1). Compiles and runs programs on Eclipse UML2 (libraries from Papyrus).

  python chapters/ch07/code/p71/run_ocl.py <Class.java> [arguments...]
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PLUG = Path(os.environ.get("OOA_TOOLCHAINS", ROOT.parent / "tools" / "vendor")) / "papyrus/Papyrus/plugins"
PREFIXES = ["org.eclipse.uml2.uml_", "org.eclipse.uml2.uml.resources_", "org.eclipse.uml2.common_",
            "org.eclipse.uml2.types_", "org.eclipse.emf.ecore_", "org.eclipse.emf.common_",
            "org.eclipse.emf.ecore.xmi_", "org.eclipse.emf.mapping.ecore2xml_", "org.eclipse.uml2.uml.profile.standard_",
            "org.eclipse.ocl_", "org.eclipse.ocl.ecore_", "org.eclipse.ocl.common_", "lpg.runtime.java_"]
CP = os.pathsep.join(str(next(p for p in PLUG.glob(pr + "*.jar") if ".source_" not in p.name)) for pr in PREFIXES)
ECJ = next(PLUG.glob("org.eclipse.jdt.core.compiler.batch_*.jar"))
BIN = Path(tempfile.gettempdir()) / "lambert_ch07"
BIN.mkdir(exist_ok=True)
ENV = dict(os.environ, JAVA_TOOL_OPTIONS="-Dfile.encoding=UTF-8 -Dstdout.encoding=UTF-8")
src = HERE / sys.argv[1]
r = subprocess.run(["java", "-jar", str(ECJ), "--release", "21", "-encoding", "UTF-8", "-nowarn", "-cp", CP,
                    "-d", str(BIN), str(src)], capture_output=True, env=ENV)
if r.returncode:
    sys.exit(r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace"))
r = subprocess.run(["java", "-cp", CP + os.pathsep + str(BIN), src.stem] + sys.argv[2:], capture_output=True, env=ENV)
print(r.stdout.decode("utf-8", "replace").rstrip())
if r.returncode:
    sys.exit(r.stderr.decode("utf-8", "replace"))

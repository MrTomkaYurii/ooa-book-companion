"""Exercises 2.1-3 and 2.1-4. Compile and run the Java programs of the solutions with BuildModel.java (Eclipse UML2 from Papyrus).

  python solutions/ch02/2.1/run_violations.py              # Violations21 (exercise 3)
  python solutions/ch02/2.1/run_violations.py ToPythonIds  # exercise 4
"""
import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CODE = ROOT / "chapters/ch02/code"
PLUG = Path(os.environ.get("OOA_TOOLCHAINS", ROOT.parent / "tools" / "vendor")) / "papyrus/Papyrus/plugins"
PREFIXES = ["org.eclipse.uml2.uml_", "org.eclipse.uml2.uml.resources_", "org.eclipse.uml2.common_",
            "org.eclipse.uml2.types_", "org.eclipse.emf.ecore_", "org.eclipse.emf.common_",
            "org.eclipse.emf.ecore.xmi_", "org.eclipse.emf.mapping.ecore2xml_", "org.eclipse.uml2.uml.profile.standard_"]
CP = os.pathsep.join(str(next(p for p in PLUG.glob(pr + "*.jar") if ".source_" not in p.name)) for pr in PREFIXES)
ECJ = next(PLUG.glob("org.eclipse.jdt.core.compiler.batch_*.jar"))
OUT = Path(tempfile.mkdtemp(prefix="sol21_"))
ENV = dict(os.environ, JAVA_TOOL_OPTIONS="-Dfile.encoding=UTF-8 -Dstdout.encoding=UTF-8")
cls = sys.argv[1] if len(sys.argv) > 1 else "Violations21"

r = subprocess.run(["java", "-jar", str(ECJ), "--release", "21", "-encoding", "UTF-8", "-nowarn", "-cp", CP, "-d", str(OUT),
                    str(CODE / "BuildModel.java"), str(HERE / f"{cls}.java")], capture_output=True, env=ENV)
if r.returncode:
    sys.exit(r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace"))
r = subprocess.run(["java", "-cp", CP + os.pathsep + str(OUT), cls, str(HERE)], capture_output=True, env=ENV)
print(r.stdout.decode("utf-8", "replace").replace("\r\n", "\n"), end="")
if r.returncode:
    sys.exit(r.stderr.decode("utf-8", "replace"))

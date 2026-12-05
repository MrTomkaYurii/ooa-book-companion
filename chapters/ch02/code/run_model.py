"""Section 2.1. Compiles and runs BuildModel.java with the Eclipse UML2/EMF libraries from Papyrus,
then checks the generated Python code.

Run from the project root:  python chapters/ch02/code/run_model.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PLUG = Path(os.environ.get("OOA_TOOLCHAINS", ROOT.parent / "tools" / "vendor")) / "papyrus/Papyrus/plugins"
PREFIXES = ["org.eclipse.uml2.uml_", "org.eclipse.uml2.uml.resources_", "org.eclipse.uml2.common_",
            "org.eclipse.uml2.types_", "org.eclipse.emf.ecore_", "org.eclipse.emf.common_",
            "org.eclipse.emf.ecore.xmi_", "org.eclipse.emf.mapping.ecore2xml_", "org.eclipse.uml2.uml.profile.standard_"]
jars = [next(p for p in PLUG.glob(pr + "*.jar") if ".source_" not in p.name) for pr in PREFIXES]
CP = os.pathsep.join(map(str, jars))
ECJ = next(PLUG.glob("org.eclipse.jdt.core.compiler.batch_*.jar"))
OUT = Path(tempfile.gettempdir()) / "lambert_ch02"
OUT.mkdir(exist_ok=True)
ENV = dict(os.environ, JAVA_TOOL_OPTIONS="-Dfile.encoding=UTF-8 -Dstdout.encoding=UTF-8")

r = subprocess.run(["java", "-jar", str(ECJ), "--release", "21", "-encoding", "UTF-8", "-nowarn", "-cp", CP,
                    "-d", str(OUT), str(HERE / "BuildModel.java")], capture_output=True, env=ENV)
if r.returncode:
    print(r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace"))
    sys.exit(1)
r = subprocess.run(["java", "-cp", CP + os.pathsep + str(OUT), "BuildModel", str(HERE)], capture_output=True, env=ENV)
print(r.stdout.decode("utf-8", "replace"))
if r.returncode:
    print(r.stderr.decode("utf-8", "replace"))
    sys.exit(1)

# check the generated code: import it and create M0 objects
sys.path.insert(0, str(HERE))
import generated_domain as g  # noqa: E402

price = g.Money(150.0, "UAH")
product = g.Product("Borshch", price, None)
item = g.OrderItem(2, price, product, None)
order = g.Order("1024", g.OrderStatus.created, None, None, items=[item])
print("6. M0: objects created from the generated classes:",
      f"order {order.number}, items {len(order.items)}, status {order.status.value}")

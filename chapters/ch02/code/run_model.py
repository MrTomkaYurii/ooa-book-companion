"""Підрозділ 2.1. Компіляція й запуск BuildModel.java з бібліотеками Eclipse UML2/EMF із Papyrus,
потім перевірка згенерованого Python-коду.

Запуск з кореня проєкту:  python chapters/ch02/code/run_model.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ТУТ = Path(__file__).resolve().parent
КОРІНЬ = ТУТ.parents[2]
PLUG = Path(os.environ.get("OOA_TOOLCHAINS", КОРІНЬ.parent / "tools" / "vendor")) / "papyrus/Papyrus/plugins"
ПРЕФІКСИ = ["org.eclipse.uml2.uml_", "org.eclipse.uml2.uml.resources_", "org.eclipse.uml2.common_",
            "org.eclipse.uml2.types_", "org.eclipse.emf.ecore_", "org.eclipse.emf.common_",
            "org.eclipse.emf.ecore.xmi_", "org.eclipse.emf.mapping.ecore2xml_", "org.eclipse.uml2.uml.profile.standard_"]
jars = [next(p for p in PLUG.glob(pr + "*.jar") if ".source_" not in p.name) for pr in ПРЕФІКСИ]
CP = os.pathsep.join(map(str, jars))
ECJ = next(PLUG.glob("org.eclipse.jdt.core.compiler.batch_*.jar"))
OUT = Path(tempfile.gettempdir()) / "lambert_ch02"
OUT.mkdir(exist_ok=True)
ENV = dict(os.environ, JAVA_TOOL_OPTIONS="-Dfile.encoding=UTF-8 -Dstdout.encoding=UTF-8")

r = subprocess.run(["java", "-jar", str(ECJ), "--release", "21", "-encoding", "UTF-8", "-nowarn", "-cp", CP,
                    "-d", str(OUT), str(ТУТ / "BuildModel.java")], capture_output=True, env=ENV)
if r.returncode:
    print(r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace"))
    sys.exit(1)
r = subprocess.run(["java", "-cp", CP + os.pathsep + str(OUT), "BuildModel", str(ТУТ)], capture_output=True, env=ENV)
print(r.stdout.decode("utf-8", "replace"))
if r.returncode:
    print(r.stderr.decode("utf-8", "replace"))
    sys.exit(1)

# перевірка згенерованого коду: імпорт і створення об'єктів M0
sys.path.insert(0, str(ТУТ))
import generated_domain as g  # noqa: E402

гр = g.Гроші(150.0, "UAH")
товар = g.Товар("Борщ", гр, None)
п = g.ПозиціяЗамовлення(2, гр, товар, None)
з = g.Замовлення("1024", g.СтатусЗамовлення.створено, None, None, позиції=[п])
print("6. M0: створено об'єкти за згенерованими класами:",
      f"замовлення {з.номер}, позицій {len(з.позиції)}, статус {з.статус.value}")

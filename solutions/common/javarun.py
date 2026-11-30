"""Компіляція і запуск Java-програм розв’язків на бібліотеках дистрибутива Papyrus.

  python solutions/common/javarun.py <шлях/Клас.java> [аргументи...]

Теку засобів задає OOA_TOOLCHAINS (типово ../tools/vendor). Класи компілюються в тимчасову теку.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

КОРІНЬ = Path(__file__).resolve().parents[2]
PLUG = Path(os.environ.get("OOA_TOOLCHAINS", КОРІНЬ.parent / "tools" / "vendor")) / "papyrus/Papyrus/plugins"
ПРЕФІКСИ = ["org.eclipse.uml2.uml_", "org.eclipse.uml2.uml.resources_", "org.eclipse.uml2.common_",
            "org.eclipse.uml2.types_", "org.eclipse.emf.ecore_", "org.eclipse.emf.common_",
            "org.eclipse.emf.ecore.xmi_", "org.eclipse.emf.mapping.ecore2xml_", "org.eclipse.uml2.uml.profile.standard_",
            "org.eclipse.ocl_", "org.eclipse.ocl.ecore_", "org.eclipse.ocl.common_", "lpg.runtime.java_"]
ENV = dict(os.environ, JAVA_TOOL_OPTIONS="-Dfile.encoding=UTF-8 -Dstdout.encoding=UTF-8")


def classpath(extra=()):
    return os.pathsep.join(str(next(p for p in sorted(PLUG.glob(pr + "*.jar")) if ".source_" not in p.name))
                           for pr in [*ПРЕФІКСИ, *extra])


def run(sources, args=(), main=None, extra=()):
    """Компілює sources і запускає main (типово — клас першого файла). Повертає (код, вивід, помилки)."""
    cp = classpath(extra)
    ecj = next(PLUG.glob("org.eclipse.jdt.core.compiler.batch_*.jar"))
    out = Path(tempfile.mkdtemp(prefix="ooa_java_"))
    sources = [Path(s) for s in sources]
    r = subprocess.run(["java", "-jar", str(ecj), "--release", "21", "-encoding", "UTF-8", "-nowarn", "-cp", cp,
                        "-d", str(out), *map(str, sources)], capture_output=True, env=ENV)
    if r.returncode:
        sys.exit(r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace"))
    r = subprocess.run(["java", "-cp", cp + os.pathsep + str(out), main or sources[0].stem, *map(str, args)],
                       capture_output=True, env=ENV)
    clean = lambda b: "\n".join(x for x in b.decode("utf-8", "replace").splitlines()
                                if not x.startswith("Picked up JAVA_TOOL_OPTIONS"))
    return r.returncode, clean(r.stdout), clean(r.stderr)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    code, out, err = run([sys.argv[1]], sys.argv[2:])
    print(out)
    if code:
        sys.exit(err)

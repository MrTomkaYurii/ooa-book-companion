"""Компіляція й запуск chapters/ch03/code/AlfCheck.java (парсер ALF з Papyrus).

  python solutions/ch03/3.3/run_alf.py <файл.alf> [...]

Парсеру потрібні Xtext, Guice і багато інших модулів, тому classpath — усі jar дистрибутива Papyrus
(передається компілятору через файл аргументів, щоб не перевищити довжину командного рядка).
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ТУТ = Path(__file__).resolve().parent
sys.path.insert(0, str(ТУТ.parents[1] / "common"))
from javarun import ENV, PLUG, ROOT as КОРІНЬ  # noqa: E402


def check(files):
    work = Path(tempfile.mkdtemp(prefix="alf_"))
    jars = [p.as_posix() for p in sorted(PLUG.glob("*.jar")) if ".source_" not in p.name]
    ecj = next(PLUG.glob("org.eclipse.jdt.core.compiler.batch_*.jar"))
    (work / "ecj.args").write_text(f'-cp "{os.pathsep.join(jars)}"\n', encoding="utf-8")
    r = subprocess.run(["java", "-jar", str(ecj), "@" + str(work / "ecj.args"), "--release", "21", "-encoding",
                        "UTF-8", "-nowarn", "-proc:none", "-d", str(work / "bin"),
                        str(КОРІНЬ / "chapters/ch03/code/AlfCheck.java")], capture_output=True, env=ENV)
    if r.returncode:
        sys.exit((r.stdout + r.stderr).decode("utf-8", "replace")[:3000])
    r = subprocess.run(["java", "-cp", str(PLUG) + os.sep + "*" + os.pathsep + str(work / "bin"), "AlfCheck",
                        *map(str, files)], capture_output=True, env=ENV)
    if r.returncode:
        sys.exit(r.stderr.decode("utf-8", "replace")[-3000:])
    return "\n".join(x for x in r.stdout.decode("utf-8", "replace").splitlines() if not x.startswith("log4j"))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(check(sys.argv[1:]))

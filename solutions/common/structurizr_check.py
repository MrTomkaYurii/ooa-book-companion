"""Validates and exports workspace.dsl with the official Structurizr CLI.

  python solutions/common/structurizr_check.py <workspace.dsl> [...]

The CLI is not part of the repository. STRUCTURIZR_CLI sets the folder with the unpacked structurizr-cli (with its
lib/ subfolder); default ~/ooa_isolated/structurizr/cli. Tested with v2025.11.09.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CLI = Path(os.environ.get("STRUCTURIZR_CLI", Path.home() / "ooa_isolated/structurizr/cli"))


def cli(*args):
    return subprocess.run(["java", "-Dfile.encoding=UTF-8", "-Dstdout.encoding=UTF-8", "-cp",
                           str(CLI / "lib") + os.sep + "*", "com.structurizr.cli.StructurizrCliApplication", *args],
                          capture_output=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for source in map(Path, sys.argv[1:]):
        work = Path(tempfile.mkdtemp(prefix="dsl_"))
        shutil.copy(source, work / "workspace.dsl")
        r = cli("validate", "-workspace", str(work / "workspace.dsl"))
        text = (r.stdout + r.stderr).decode("utf-8", "replace").strip()
        print(f"{source.as_posix()}: validate — " + ("OK" if r.returncode == 0 else "ERROR"))
        if r.returncode:
            print("   " + text.splitlines()[-1].replace(str(work) + os.sep, ""))
            continue
        r = cli("export", "-workspace", str(work / "workspace.dsl"), "-format", "plantuml/c4plantuml",
                "-output", str(work / "out"))
        if r.returncode:
            print("   export: ERROR " + (r.stdout + r.stderr).decode("utf-8", "replace")[-300:])
            continue
        for f in sorted((work / "out").glob("*.puml")):
            if f.stem.endswith("-key"):
                continue
            lines = f.read_text(encoding="utf-8").splitlines()
            print(f"   export {f.name}: relationships {sum(x.strip().startswith('Rel') for x in lines)}")

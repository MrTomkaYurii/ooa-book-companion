"""Section 1.3. Compiling and running six implementations of the case-study fragment; comparing the output.

Run from the project root:  python chapters/ch01/code/p13/run_all.py
Tools: Python; Java 21 + ECJ from Papyrus; .NET 10 (dotnet run file.cs); Node.js (type stripping);
Kotlin (tools/kotlin_dl/kotlinc, the compiler is invoked through java); Rust (tools/rust, host x86_64-pc-windows-gnu).
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BUILD = Path(tempfile.gettempdir()) / "lambert_p13"
BUILD.mkdir(exist_ok=True)
ECJ = next((Path(os.environ.get("OOA_TOOLCHAINS", ROOT.parent / "tools" / "vendor")) / "papyrus/Papyrus/plugins").glob("org.eclipse.jdt.core.compiler.batch_*.jar"))
KOTLIN_HOME = Path(os.environ.get("OOA_TOOLCHAINS", ROOT.parent / "tools" / "vendor")) / "kotlin_dl/kotlinc"
CARGO_BIN = Path(os.environ.get("OOA_TOOLCHAINS", ROOT.parent / "tools" / "vendor")) / "rust/cargo/bin"
ENV = dict(os.environ, RUSTUP_HOME=str(Path(os.environ.get("OOA_TOOLCHAINS", ROOT.parent / "tools" / "vendor")) / "rust/rustup"), CARGO_HOME=str(Path(os.environ.get("OOA_TOOLCHAINS", ROOT.parent / "tools" / "vendor")) / "rust/cargo"),
           PATH=str(CARGO_BIN) + os.pathsep + os.environ["PATH"], DOTNET_CLI_TELEMETRY_OPTOUT="1",
           JAVA_TOOL_OPTIONS="-Dfile.encoding=UTF-8 -Dstdout.encoding=UTF-8")


def execute(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, env=ENV, **kw)
    output = r.stdout.decode("utf-8", "replace")
    if r.returncode != 0:
        raise RuntimeError(f"{cmd[0]}: exit code {r.returncode}\n{output}\n{r.stderr.decode('utf-8', 'replace')}")
    return output


def python():
    return execute([sys.executable, str(HERE / "order.py")])


def java():
    out = BUILD / "java"
    execute(["java", "-jar", str(ECJ), "--release", "21", "-encoding", "UTF-8", "-d", str(out),
              "-nowarn", str(HERE / "OrderDemo.java")])
    return execute(["java", "-cp", str(out), "OrderDemo"])


def csharp():
    return execute(["dotnet", "run", str(HERE / "order.cs")])


def typescript():
    return execute(["node", str(HERE / "order.ts")])


def kotlin():
    jar = BUILD / "order_kt.jar"
    execute(["java", "-Xmx1g", "-cp", str(KOTLIN_HOME / "lib" / "*"), "org.jetbrains.kotlin.cli.jvm.K2JVMCompiler",
              "-kotlin-home", str(KOTLIN_HOME), "-no-reflect", str(HERE / "order.kt"), "-include-runtime", "-d", str(jar)])
    return execute(["java", "-jar", str(jar)])


def rust():
    exe = BUILD / "order_rs.exe"
    execute([str(CARGO_BIN / "rustc.exe"), "--edition", "2021", "-O", "-o", str(exe), str(HERE / "order.rs")])
    return execute([str(exe)])


LANGUAGES = [("Python", python), ("Java", java), ("C#", csharp), ("TypeScript", typescript),
        ("Kotlin", kotlin), ("Rust", rust)]

if __name__ == "__main__":
    results = {}
    for name, f in LANGUAGES:
        try:
            results[name] = f().replace("\r\n", "\n").strip()
            print(f"{name:<11} OK")
        except Exception as e:  # noqa: BLE001
            print(f"{name:<11} ERROR: {e}")
    reference = results.get("Python")
    print("\nOutput (Python):\n" + (reference or "—"))
    print("\nMatch with the reference:", ", ".join(f"{n}: {'yes' if v == reference else 'NO'}" for n, v in results.items()))

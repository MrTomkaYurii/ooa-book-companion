"""Підрозділ 1.3. Компіляція й запуск шести реалізацій фрагмента кейсу; порівняння виводу.

Запуск з кореня проєкту:  python chapters/ch01/code/p13/run_all.py
Інструменти: Python; Java 21 + ECJ із Papyrus; .NET 10 (dotnet run файл.cs); Node.js (вилучення типів);
Kotlin (tools/kotlin_dl/kotlinc, компілятор викликається через java); Rust (tools/rust, хост x86_64-pc-windows-gnu).
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ТУТ = Path(__file__).resolve().parent
КОРІНЬ = ТУТ.parents[3]
ЗБІРКА = Path(tempfile.gettempdir()) / "lambert_p13"
ЗБІРКА.mkdir(exist_ok=True)
ECJ = next((Path(os.environ.get("OOA_TOOLCHAINS", КОРІНЬ.parent / "tools" / "vendor")) / "papyrus/Papyrus/plugins").glob("org.eclipse.jdt.core.compiler.batch_*.jar"))
KOTLIN_HOME = Path(os.environ.get("OOA_TOOLCHAINS", КОРІНЬ.parent / "tools" / "vendor")) / "kotlin_dl/kotlinc"
CARGO_BIN = Path(os.environ.get("OOA_TOOLCHAINS", КОРІНЬ.parent / "tools" / "vendor")) / "rust/cargo/bin"
ENV = dict(os.environ, RUSTUP_HOME=str(Path(os.environ.get("OOA_TOOLCHAINS", КОРІНЬ.parent / "tools" / "vendor")) / "rust/rustup"), CARGO_HOME=str(Path(os.environ.get("OOA_TOOLCHAINS", КОРІНЬ.parent / "tools" / "vendor")) / "rust/cargo"),
           PATH=str(CARGO_BIN) + os.pathsep + os.environ["PATH"], DOTNET_CLI_TELEMETRY_OPTOUT="1",
           JAVA_TOOL_OPTIONS="-Dfile.encoding=UTF-8 -Dstdout.encoding=UTF-8")


def виконати(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, env=ENV, **kw)
    вихід = r.stdout.decode("utf-8", "replace")
    if r.returncode != 0:
        raise RuntimeError(f"{cmd[0]}: код {r.returncode}\n{вихід}\n{r.stderr.decode('utf-8', 'replace')}")
    return вихід


def python():
    return виконати([sys.executable, str(ТУТ / "order.py")])


def java():
    out = ЗБІРКА / "java"
    виконати(["java", "-jar", str(ECJ), "--release", "21", "-encoding", "UTF-8", "-d", str(out),
              "-nowarn", str(ТУТ / "Order.java")])
    return виконати(["java", "-cp", str(out), "Order"])


def csharp():
    return виконати(["dotnet", "run", str(ТУТ / "order.cs")])


def typescript():
    return виконати(["node", str(ТУТ / "order.ts")])


def kotlin():
    jar = ЗБІРКА / "order_kt.jar"
    виконати(["java", "-Xmx1g", "-cp", str(KOTLIN_HOME / "lib" / "*"), "org.jetbrains.kotlin.cli.jvm.K2JVMCompiler",
              "-kotlin-home", str(KOTLIN_HOME), "-no-reflect", str(ТУТ / "order.kt"), "-include-runtime", "-d", str(jar)])
    return виконати(["java", "-jar", str(jar)])


def rust():
    exe = ЗБІРКА / "order_rs.exe"
    виконати([str(CARGO_BIN / "rustc.exe"), "--edition", "2021", "-O", "-o", str(exe), str(ТУТ / "order.rs")])
    return виконати([str(exe)])


МОВИ = [("Python", python), ("Java", java), ("C#", csharp), ("TypeScript", typescript),
        ("Kotlin", kotlin), ("Rust", rust)]

if __name__ == "__main__":
    результати = {}
    for назва, f in МОВИ:
        try:
            результати[назва] = f().replace("\r\n", "\n").strip()
            print(f"{назва:<11} OK")
        except Exception as e:  # noqa: BLE001
            print(f"{назва:<11} ПОМИЛКА: {e}")
    еталон = результати.get("Python")
    print("\nВивід (Python):\n" + (еталон or "—"))
    print("\nЗбіг з еталоном:", ", ".join(f"{н}: {'так' if в == еталон else 'НІ'}" for н, в in результати.items()))

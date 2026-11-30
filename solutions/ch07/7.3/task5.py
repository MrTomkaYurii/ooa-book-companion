"""Завдання 7.3-5. Незалежність інваріантів v6 валідатором моделей USE.

  python solutions/ch07/7.3/task5.py [тека USE 7.0.x]

Потрібен USE 7.0.1: плагін ModelValidator 5.2.0 не працює з ядром USE 7.5.0 (NoSuchMethodError).
Типова тека — ~/ooa_isolated/use701/use-7.0.1. Файли меж лежать у теці use/.
"""
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "7.1"))
sys.stdout.reconfigure(encoding="utf-8")
from use_catalog import latin  # noqa: E402

HOME = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "ooa_isolated/use701/use-7.0.1"
USE = HERE / "use"


def shell(folder, model, command):
    r = subprocess.run(["java", "-Dfile.encoding=UTF-8", "-jar", str(HOME / "lib/use-gui.jar"), "-nogui", "-nr",
                        f"-H={HOME}", model], input=command + "\nquit\n", capture_output=True, encoding="utf-8",
                       errors="replace", cwd=folder, timeout=600)
    return r.stdout + r.stderr


source = (USE / "v6_uk.use").read_text(encoding="utf-8")
(USE / "v6.use").write_text(latin(source), encoding="utf-8", newline="\n")
names = {latin(n): n for n in re.findall(r"inv (\S+):", source)}


def independence(bounds, invariant="all"):
    start = time.perf_counter()
    out = shell(USE, "v6.use", f"modelvalidator -invIndep {bounds} {invariant}")
    found = re.findall(r"INFO: \S+::(\S+): (.+)", out)
    assert found, out[-1500:]
    return {names[n]: verdict.strip() for n, verdict in found}, time.perf_counter() - start


for title, bounds in (("одне замовлення, типові межі атрибутів", "one_order_default_attrs.properties"),
                      ("одне замовлення, фактичнийЧас може бути порожнім", "one_order.properties")):
    verdicts, seconds = independence(bounds)
    print(f"== {title} ({seconds:.1f} с разом із запуском USE)")
    for name, verdict in verdicts.items():
        print(f"   {name:34} {verdict}")
    print(f"   незалежних: {sum(v == 'Independent' for v in verdicts.values())} з {len(verdicts)}")
print("== два замовлення: інваріанти, яких не можна порушити з одним")
for invariant in ("Курєр::Кр1_неБільшеОднієїАктивної", "Замовлення::У1_унікальнийНомер", "Замовлення::У2_унікальнийКод"):
    verdicts, _ = independence("two_orders.properties", latin(invariant))
    for name, verdict in verdicts.items():
        print(f"   {name:34} {verdict}")
print("== проба суми: 2 елементи зі значенням 2, сума = 4 (очевидно здійсненно)")
for line in shell(USE / "probe_sum", "probe.use", "modelvalidator -validate probe.properties").splitlines():
    if re.search(r"INFO: (UN)?(TRIVIALLY_)?(UN)?SATISFIABLE|sum expression", line):
        print("   " + re.sub(r"^.*?(INFO|WARN): ", "", line))

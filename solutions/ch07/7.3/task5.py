"""Exercise 7.3-5. Independence of the invariants of v6 by the USE model validator.

  python solutions/ch07/7.3/task5.py [USE 7.0.x folder]

USE 7.0.1 is needed: the ModelValidator 5.2.0 plugin does not work with the USE 7.5.0 core (NoSuchMethodError).
The default folder is ~/ooa_isolated/use701/use-7.0.1. The bounds files are in use/.
"""
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding="utf-8")
HOME = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "ooa_isolated/use701/use-7.0.1"
USE = HERE / "use"


def shell(folder, model, command):
    r = subprocess.run(["java", "-Dfile.encoding=UTF-8", "-jar", str(HOME / "lib/use-gui.jar"), "-nogui", "-nr",
                        f"-H={HOME}", model], input=command + "\nquit\n", capture_output=True, encoding="utf-8",
                       errors="replace", cwd=folder, timeout=600)
    return r.stdout + r.stderr





def independence(bounds, invariant="all"):
    start = time.perf_counter()
    out = shell(USE, "v6.use", f"modelvalidator -invIndep {bounds} {invariant}")
    found = re.findall(r"INFO: \S+::(\S+): (.+)", out)
    assert found, out[-1500:]
    return {n: verdict.strip() for n, verdict in found}, time.perf_counter() - start


for title, bounds in (("one order, default attribute bounds", "one_order_default_attrs.properties"),
                      ("one order, actualTime may be empty", "one_order.properties")):
    verdicts, seconds = independence(bounds)
    print(f"== {title} ({seconds:.1f} s including the start of USE)")
    for name, verdict in verdicts.items():
        print(f"   {name:34} {verdict}")
    print(f"   independent: {sum(v == 'Independent' for v in verdicts.values())} of {len(verdicts)}")
print("== two orders: invariants that cannot be violated with one")
for invariant in ("Courier::Cr1_atMostOneActive", "Order::U1_uniqueNumber", "Order::U2_uniqueCode"):
    verdicts, _ = independence("two_orders.properties", invariant)
    for name, verdict in verdicts.items():
        print(f"   {name:34} {verdict}")
print("== sum probe: 2 elements with the value 2, sum = 4 (obviously satisfiable)")
for line in shell(USE / "probe_sum", "probe.use", "modelvalidator -validate probe.properties").splitlines():
    if re.search(r"INFO: (UN)?(TRIVIALLY_)?(UN)?SATISFIABLE|sum expression", line):
        print("   " + re.sub(r"^.*?(INFO|WARN): ", "", line))

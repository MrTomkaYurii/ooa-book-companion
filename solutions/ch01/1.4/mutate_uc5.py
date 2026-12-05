"""Exercise 1.4-3. Mutation check of the tests: each mutant removes the implementation of one contract item."""
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
MUTANTS = {
    "R2 no owner check": ("if o.customer_id != customer_id:", "if False:"),
    "R3 repeated cancel allowed": ("(OrderStatus.CREATED, OrderStatus.PAID)",
                                         "(OrderStatus.CREATED, OrderStatus.PAID, OrderStatus.CANCELLED)"),
    "R4 no reason check": ("if not reason.strip():", "if False:"),
    "P1 reason not stored": ("self._cancellation_reason = reason", "pass"),
    "P3 bonuses not credited": ("customer.add_bonuses(self.bonuses)", "pass"),
    "P4 courier not unlinked": ("self._courier_id = None                                                            # P4", "pass"),
    "Atomicity: changes before check R4": (
        "        if not reason.strip():                                                           # R4\n"
        "            raise PreconditionViolation(\"a cancellation reason is required\")\n",
        ""),
}
code = (HERE / "uc5.py").read_text(encoding="utf-8")
killed = 0
for name, (old, new) in MUTANTS.items():
    assert old in code, name
    tmp = Path(tempfile.mkdtemp())
    (tmp / "uc5.py").write_text(code.replace(old, new, 1), encoding="utf-8")
    (tmp / "test_uc5.py").write_text((HERE / "test_uc5.py").read_text(encoding="utf-8"), encoding="utf-8")
    r = subprocess.run([sys.executable, str(tmp / "test_uc5.py")], capture_output=True, text=True, encoding="utf-8")
    dead = r.returncode != 0
    killed += dead
    failed = [ln.split(" (")[0] for ln in r.stderr.splitlines() if ln.startswith(("FAIL:", "ERROR:"))]
    print(f"{'killed  ' if dead else 'SURVIVED'} {name:<38} {', '.join(f.split()[-1] for f in failed)}")
print(f"\nMutants killed: {killed}/{len(MUTANTS)}")

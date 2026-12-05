"""Exercise 2.3-4. Check of the merge_puml.py driver in real git on three scenarios.

  python solutions/ch02/2.3/merge_demo.py

For every scenario a temporary repository is created: first a merge WITHOUT the driver (standard git),
then the same with the driver registered through .gitattributes and git config.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DRIVER = (HERE / "merge_puml.py").as_posix()

BASE = """@startuml domain
hide circle
class Merchant {
  name : String
  address : Address
}
class Product {
  name : String
  price : Money
}
Merchant "1" *-- "0..*" Product : offers >
@enduml
"""

ADDRESS = "  address : Address\n"
SCENARIOS = {
    "1. Listing 2.14: different attributes in the same class": (
        [(ADDRESS, ADDRESS + "  minOrder : Money\n")],
        [(ADDRESS, ADDRESS + "  rating : Real [0..1]\n")]),
    "2. A real contradiction: the same attribute, different types": (
        [(ADDRESS, ADDRESS + "  rating : Integer\n")],
        [(ADDRESS, ADDRESS + "  rating : Real [0..1]\n")]),
    "3. Different classes + a new association in one branch": (
        [("  price : Money\n", "  price : Money\n  description : String [0..1]\n")],
        [(ADDRESS, ADDRESS + "  phone : String\n"),
         ("@enduml", 'class Category {\n  name : String\n}\nProduct "0..*" -- "1" Category : belongs to >\n@enduml')]),
}


def git(d, *a, check=True):
    return subprocess.run(["git", "-C", str(d), "-c", "user.name=demo", "-c", "user.email=demo@example.invalid", *a],
                          capture_output=True, text=True, encoding="utf-8", check=check)


def apply(text, edits):
    for a, b in edits:
        assert a in text, a
        text = text.replace(a, b, 1)
    return text


def trial(name, ours, theirs, with_driver):
    d = Path(tempfile.mkdtemp(prefix="merge_"))
    git(d, "init", "-q", "-b", "main")
    if with_driver:
        (d / ".gitattributes").write_text("*.puml merge=puml\n", encoding="utf-8")
        git(d, "config", "merge.puml.name", "semantic PlantUML merge")
        git(d, "config", "merge.puml.driver", f'"{sys.executable}" "{DRIVER}" %O %A %B')
    f = d / "domain.puml"
    f.write_text(BASE, encoding="utf-8")
    git(d, "add", "-A")
    git(d, "commit", "-qm", "base")
    git(d, "checkout", "-qb", "feature")
    f.write_text(apply(BASE, theirs), encoding="utf-8")
    git(d, "commit", "-qam", "feature")
    git(d, "checkout", "-q", "main")
    f.write_text(apply(BASE, ours), encoding="utf-8")
    git(d, "commit", "-qam", "main")
    r = git(d, "merge", "feature", "-m", "merge", check=False)
    result = f.read_text(encoding="utf-8")
    ok = r.returncode == 0
    changes = ""
    if ok:
        base = d / "base.puml"
        base.write_text(BASE, encoding="utf-8")
        m = subprocess.run([sys.executable, str(ROOT / "tools/model_diff.py"), str(base), str(f)],
                           capture_output=True, text=True, encoding="utf-8")
        changes = "\n".join("      " + x.strip() for x in m.stdout.splitlines()[1:])
    shutil.rmtree(d, ignore_errors=True)
    return ok, result, changes


for name, (ours, theirs) in SCENARIOS.items():
    print(f"=== {name}")
    for driver in (False, True):
        ok, text, changes = trial(name, ours, theirs, driver)
        print(f"  {'with the driver' if driver else 'standard git   '}: {'merged' if ok else 'CONFLICT'}")
        if driver:
            print("    result:\n" + "\n".join("      " + x for x in text.splitlines()))
            if changes:
                print("    model_diff base → result:\n" + changes)

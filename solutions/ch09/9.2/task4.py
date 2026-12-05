"""Exercise 9.2-4. A reference set for an own domain (library): 10 invariants, snapshots, mutants.

The evaluator is tools/ocl_mini through Model/World of tools/ssd_check. A mutant is detected if on at least one
snapshot its value differs from the reference. Snapshots: the base one and point perturbations.
"""
import copy
import hashlib
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from model_evolution import parse_domain  # noqa: E402
from ssd_check import Model, World, Evaluator, Ref, ocl_parse  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding="utf-8")

PUML = """class Reader {
  card : String
  debt : Integer
  blocked : Boolean
}
class Book {
  inventory : String
  year : Integer
}
class Loan {
  loanDay : Integer
  term : Integer
  returnDay : Integer [0..1]
  extensions : Integer
}
Reader "1" -- "0..*" Loan : receives >
Book "1" -- "0..*" Loan : lent >
"""
ROLES = ["Reader -- Loan : reader / loans", "Book -- Loan : book / loans"]

# (name, class, reference, three mutants)
INV = [
    ("L1_term", "Loan", "self.term >= 1 and self.term <= 30",
     ["self.term >= 0 and self.term <= 30", "self.term >= 1 and self.term < 30", "self.term >= 1"]),
    ("L2_returnAfterLoan", "Loan", "self.returnDay <> null implies self.returnDay >= self.loanDay",
     ["self.returnDay <> null implies self.returnDay > self.loanDay",
      "self.returnDay >= self.loanDay", "self.returnDay <> null implies self.returnDay <= self.loanDay"]),
    ("L3_extensions", "Loan", "self.extensions >= 0 and self.extensions <= 2",
     ["self.extensions <= 2", "self.extensions >= 0 and self.extensions <= 3", "self.extensions >= 0 and self.extensions < 2"]),
    ("L4_debt", "Reader", "self.debt >= 0", ["self.debt > 0", "self.debt >= -100", "self.debt <= 0"]),
    ("L5_blocking", "Reader", "self.debt > 100 implies self.blocked",
     ["self.debt >= 100 implies self.blocked", "self.blocked implies self.debt > 100",
      "self.debt > 1000 implies self.blocked"]),
    ("L6_limit", "Reader", "self.loans->select(v | v.returnDay = null)->size() <= 5",
     ["self.loans->size() <= 5", "self.loans->select(v | v.returnDay = null)->size() < 5",
      "self.loans->select(v | v.returnDay <> null)->size() <= 5"]),
    ("L7_blockedWithoutOpen", "Reader",
     "self.blocked implies self.loans->forAll(v | v.returnDay <> null)",
     ["self.blocked implies self.loans->isEmpty()", "self.loans->forAll(v | v.returnDay <> null)",
      "self.blocked implies self.loans->exists(v | v.returnDay <> null)"]),
    ("L8_oneHolder", "Book", "self.loans->select(v | v.returnDay = null)->size() <= 1",
     ["self.loans->size() <= 1", "self.loans->select(v | v.returnDay = null)->size() <= 2",
      "self.loans->select(v | v.returnDay = null)->size() = 1"]),
    ("L9_uniqueCard", "Reader", "Reader.allInstances()->isUnique(r | r.card)",
     ["Reader.allInstances()->isUnique(r | r.debt)", "self.card <> null", "Reader.allInstances()->size() <= 1"]),
    ("L10_publicationYear", "Book", "self.year >= 1450 and self.year <= 2026",
     ["self.year > 1450 and self.year <= 2026", "self.year >= 1450", "self.year <= 2026"]),
]


def base():
    o = {"r1": {"class": "Reader", "card": "A1", "debt": 0, "blocked": False},
         "r2": {"class": "Reader", "card": "A2", "debt": 50, "blocked": False},
         "b1": {"class": "Book", "inventory": "I1", "year": 2000},
         "l1": {"class": "Loan", "loanDay": 10, "term": 14, "extensions": 0}}
    return {"objects": o, "links": [["l1", "reader", "r1"], ["l1", "book", "b1"]]}


def loans(s, n, returned=None, same_book=False):
    for i in range(2, n + 1):
        s["objects"][f"l{i}"] = {"class": "Loan", "loanDay": 10, "term": 14, "extensions": 0}
        book = "b1" if same_book else f"b{i}"
        if not same_book:
            s["objects"][book] = {"class": "Book", "inventory": f"I{i}", "year": 2000}
        s["links"] += [[f"l{i}", "reader", "r1"], [f"l{i}", "book", book]]
    if returned:
        for i in range(1, returned + 1):
            s["objects"][f"l{i}"]["returnDay"] = 20


def snapshots():
    out = [("base", base())]

    def add(name, f):
        s = base()
        f(s)
        out.append((name, s))

    for oid, attr, values in (("l1", "term", (0, 1, 30, 31)), ("l1", "returnDay", (9, 10, 11)),
                              ("l1", "extensions", (-1, 2, 3)), ("r1", "debt", (-1, 0, 100, 101, 2000)),
                              ("b1", "year", (1449, 1450, 2026, 2027))):
        for v in values:
            add(f"{oid}.{attr}={v}", lambda s, o=oid, a=attr, v=v: s["objects"][o].__setitem__(a, v))
    for n in (5, 6):
        add(f"{n} open loans", lambda s, n=n: loans(s, n))
        add(f"{n} loans, all returned", lambda s, n=n: loans(s, n, returned=n))
    add("5 loans, 1 returned", lambda s: loans(s, 5, returned=1))
    add("6 loans, 1 returned", lambda s: loans(s, 6, returned=1))
    add("two loans of one book", lambda s: loans(s, 2, same_book=True))
    add("three loans of one book", lambda s: loans(s, 3, same_book=True))
    add("blocked with a loan", lambda s: s["objects"]["r1"].update(blocked=True, debt=200))
    add("blocked, everything returned", lambda s: (s["objects"]["r1"].update(blocked=True), loans(s, 1, returned=1)))
    add("debt 200 without blocking", lambda s: s["objects"]["r1"].update(debt=200))
    add("equal cards", lambda s: s["objects"]["r2"].update(card="A1"))
    add("equal debt", lambda s: s["objects"]["r2"].update(debt=0))
    # added after the first run to kill two surviving mutants (L7, L8)
    add("blocked: 1 returned, 1 open", lambda s: (s["objects"]["r1"].update(blocked=True), loans(s, 2, returned=1)))
    add("the book returned and lent again", lambda s: loans(s, 2, returned=1, same_book=True))
    return out


def main():
    tmp = Path(tempfile.mkdtemp()) / "lib.puml"
    tmp.write_text(PUML, encoding="utf-8")
    model = Model(parse_domain(str(tmp)), ROLES)
    snaps = snapshots()
    worlds = [World(model, copy.deepcopy(s), "2026-01-01T00:00", 1) for _, s in snaps]

    def vector(cls, expr):
        ast = ocl_parse(expr)
        vec = []
        for w in worlds:
            ev, vals = Evaluator(w), []
            for r in w.all_instances(cls):
                try:
                    vals.append(bool(ev.ev(ast, {"self": r})))
                except Exception:
                    vals.append("E")
            vec.append("E" if "E" in vals else all(vals))
        return vec

    manifest = {"reference": "library-v1", "snapshots": len(snaps), "tasks": []}
    killed = total = 0
    for name, cls, ref, mutants in INV:
        rv = vector(cls, ref)
        alive = [m for m in mutants if vector(cls, m) == rv]
        killed += len(mutants) - len(alive)
        total += len(mutants)
        print(f"{name:28} true on {rv.count(True):2}, false on {rv.count(False):2}, E {rv.count('E')}; "
              f"mutants detected {len(mutants) - len(alive)}/{len(mutants)}" + ("".join(f"\n      survived: {m}" for m in alive)))
        manifest["tasks"].append({"name": name, "context": cls, "reference": ref, "mutants": mutants, "alive": alive})
    manifest["fingerprint"] = hashlib.sha256(json.dumps([INV, snaps], ensure_ascii=False).encode()).hexdigest()[:16]
    (HERE / "task4_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(f"\nSnapshots {len(snaps)}; mutants detected {killed} of {total}")


main()

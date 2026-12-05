"""FOR UKRAINIAN TEXT: the frozen Ukrainian version of task4.py, used by the recorded LLM exercise 9.1-3.

Завдання 9.2-4. Еталон власної предметної області (бібліотека): 10 інваріантів, знімки, мутанти.

Обчислювач — tools/ocl_mini через Model/World із tools/ssd_check. Мутант виявлений, якщо хоча б на одному
знімку його значення відрізняється від еталонного. Знімки: базовий і точкові збурення.
"""
import copy
import hashlib
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from model_evolution_uk import parse_domain  # noqa: E402
from ssd_check_uk import Model, World, Evaluator, Ref, ocl_parse  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding="utf-8")

PUML = """class Читач {
  квиток : String
  борг : Integer
  заблокований : Boolean
}
class Книга {
  інвентарний : String
  рік : Integer
}
class Видача {
  деньВидачі : Integer
  строк : Integer
  деньПовернення : Integer [0..1]
  продовжень : Integer
}
Читач "1" -- "0..*" Видача : отримує >
Книга "1" -- "0..*" Видача : видається >
"""
ROLES = ["Читач -- Видача : читач / видачі", "Книга -- Видача : книга / видачі"]

# (назва, клас, еталон, три мутанти)
INV = [
    ("Б1_строк", "Видача", "self.строк >= 1 and self.строк <= 30",
     ["self.строк >= 0 and self.строк <= 30", "self.строк >= 1 and self.строк < 30", "self.строк >= 1"]),
    ("Б2_поверненняПісляВидачі", "Видача", "self.деньПовернення <> null implies self.деньПовернення >= self.деньВидачі",
     ["self.деньПовернення <> null implies self.деньПовернення > self.деньВидачі",
      "self.деньПовернення >= self.деньВидачі", "self.деньПовернення <> null implies self.деньПовернення <= self.деньВидачі"]),
    ("Б3_продовжень", "Видача", "self.продовжень >= 0 and self.продовжень <= 2",
     ["self.продовжень <= 2", "self.продовжень >= 0 and self.продовжень <= 3", "self.продовжень >= 0 and self.продовжень < 2"]),
    ("Б4_борг", "Читач", "self.борг >= 0", ["self.борг > 0", "self.борг >= -100", "self.борг <= 0"]),
    ("Б5_блокування", "Читач", "self.борг > 100 implies self.заблокований",
     ["self.борг >= 100 implies self.заблокований", "self.заблокований implies self.борг > 100",
      "self.борг > 1000 implies self.заблокований"]),
    ("Б6_ліміт", "Читач", "self.видачі->select(в | в.деньПовернення = null)->size() <= 5",
     ["self.видачі->size() <= 5", "self.видачі->select(в | в.деньПовернення = null)->size() < 5",
      "self.видачі->select(в | в.деньПовернення <> null)->size() <= 5"]),
    ("Б7_заблокованийБезНових", "Читач",
     "self.заблокований implies self.видачі->forAll(в | в.деньПовернення <> null)",
     ["self.заблокований implies self.видачі->isEmpty()", "self.видачі->forAll(в | в.деньПовернення <> null)",
      "self.заблокований implies self.видачі->exists(в | в.деньПовернення <> null)"]),
    ("Б8_книгаОдному", "Книга", "self.видачі->select(в | в.деньПовернення = null)->size() <= 1",
     ["self.видачі->size() <= 1", "self.видачі->select(в | в.деньПовернення = null)->size() <= 2",
      "self.видачі->select(в | в.деньПовернення = null)->size() = 1"]),
    ("Б9_унікальнийКвиток", "Читач", "Читач.allInstances()->isUnique(ч | ч.квиток)",
     ["Читач.allInstances()->isUnique(ч | ч.борг)", "self.квиток <> null", "Читач.allInstances()->size() <= 1"]),
    ("Б10_рікДоВидачі", "Книга", "self.рік >= 1450 and self.рік <= 2026",
     ["self.рік > 1450 and self.рік <= 2026", "self.рік >= 1450", "self.рік <= 2026"]),
]


def base():
    o = {"ч1": {"клас": "Читач", "квиток": "A1", "борг": 0, "заблокований": False},
         "ч2": {"клас": "Читач", "квиток": "A2", "борг": 50, "заблокований": False},
         "к1": {"клас": "Книга", "інвентарний": "И1", "рік": 2000},
         "в1": {"клас": "Видача", "деньВидачі": 10, "строк": 14, "продовжень": 0}}
    return {"обʼєкти": o, "звʼязки": [["в1", "читач", "ч1"], ["в1", "книга", "к1"]]}


def loans(s, n, returned=None, same_book=False):
    for i in range(2, n + 1):
        s["обʼєкти"][f"в{i}"] = {"клас": "Видача", "деньВидачі": 10, "строк": 14, "продовжень": 0}
        book = "к1" if same_book else f"к{i}"
        if not same_book:
            s["обʼєкти"][book] = {"клас": "Книга", "інвентарний": f"И{i}", "рік": 2000}
        s["звʼязки"] += [[f"в{i}", "читач", "ч1"], [f"в{i}", "книга", book]]
    if returned:
        for i in range(1, returned + 1):
            s["обʼєкти"][f"в{i}"]["деньПовернення"] = 20


def snapshots():
    out = [("базовий", base())]

    def add(name, f):
        s = base()
        f(s)
        out.append((name, s))

    for oid, attr, values in (("в1", "строк", (0, 1, 30, 31)), ("в1", "деньПовернення", (9, 10, 11)),
                              ("в1", "продовжень", (-1, 2, 3)), ("ч1", "борг", (-1, 0, 100, 101, 2000)),
                              ("к1", "рік", (1449, 1450, 2026, 2027))):
        for v in values:
            add(f"{oid}.{attr}={v}", lambda s, o=oid, a=attr, v=v: s["обʼєкти"][o].__setitem__(a, v))
    for n in (5, 6):
        add(f"{n} відкритих видач", lambda s, n=n: loans(s, n))
        add(f"{n} видач, усі повернені", lambda s, n=n: loans(s, n, returned=n))
    add("5 видач, 1 повернена", lambda s: loans(s, 5, returned=1))
    add("6 видач, 1 повернена", lambda s: loans(s, 6, returned=1))
    add("дві видачі однієї книги", lambda s: loans(s, 2, same_book=True))
    add("три видачі однієї книги", lambda s: loans(s, 3, same_book=True))
    add("заблокований з видачею", lambda s: s["обʼєкти"]["ч1"].update(заблокований=True, борг=200))
    add("заблокований, усе повернено", lambda s: (s["обʼєкти"]["ч1"].update(заблокований=True), loans(s, 1, returned=1)))
    add("борг 200 без блокування", lambda s: s["обʼєкти"]["ч1"].update(борг=200))
    add("однакові квитки", lambda s: s["обʼєкти"]["ч2"].update(квиток="A1"))
    add("однаковий борг", lambda s: s["обʼєкти"]["ч2"].update(борг=0))
    # додано після першого запуску, щоб убити двох живих мутантів (Б7, Б8)
    add("заблокований: 1 повернена, 1 відкрита", lambda s: (s["обʼєкти"]["ч1"].update(заблокований=True), loans(s, 2, returned=1)))
    add("книгу повернули й видали знову", lambda s: loans(s, 2, returned=1, same_book=True))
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

    manifest = {"еталон": "бібліотека-v1", "знімків": len(snaps), "завдання": []}
    killed = total = 0
    for name, cls, ref, mutants in INV:
        rv = vector(cls, ref)
        alive = [m for m in mutants if vector(cls, m) == rv]
        killed += len(mutants) - len(alive)
        total += len(mutants)
        print(f"{name:28} істинний на {rv.count(True):2}, хибний на {rv.count(False):2}, E {rv.count('E')}; "
              f"мутантів виявлено {len(mutants) - len(alive)}/{len(mutants)}" + ("".join(f"\n      живий: {m}" for m in alive)))
        manifest["завдання"].append({"назва": name, "контекст": cls, "еталон": ref, "мутанти": mutants, "живі": alive})
    manifest["відбиток"] = hashlib.sha256(json.dumps([INV, snaps], ensure_ascii=False).encode()).hexdigest()[:16]
    (HERE / "task4_manifest_uk.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(f"\nЗнімків {len(snaps)}; мутантів виявлено {killed} з {total}")


# the library is imported by 9.1/task3.py; run task4.py for the report
if __name__ == "__main__":
    main()

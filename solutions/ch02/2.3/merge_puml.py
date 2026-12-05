"""Exercise 2.3-4. A Git merge driver for PlantUML models: a three-way merge at the level of model elements.

Registration (from the root of the repository with the models):
  git config merge.puml.name  "semantic PlantUML merge"
  git config merge.puml.driver "python <path>/merge_puml.py %O %A %B"
  echo "*.puml merge=puml" >> .gitattributes

Git calls the driver with three files: %O — the common ancestor, %A — our version (the result is written here),
%B — their version. Exit code 0 — merged without conflicts, 1 — conflicts (markers in the result).

Rules:
  • the file is split into classifier blocks (class/enum/interface … { … }) and the other lines (associations etc.);
  • a classifier member is identified by NAME (an attribute up to ":", a literal by the whole line), so adding
    different members at the same place (listing 2.14) is not a conflict but a union;
  • the standard three-way rule for every member: equal changes → accepted; changed on one side → the change
    is accepted; changed differently on both sides (same attribute, different types) → CONFLICT;
  • removing a classifier on one side and changing it on the other → CONFLICT;
  • the other lines are merged as a set in the order of "our" version; "their" new lines go before @enduml.
"""
import re
import sys
from pathlib import Path

HEAD = re.compile(r"^\s*(abstract\s+)?(class|enum|interface)\s+\"?([^\s\"{<]+)")


def parse(text):
    """→ (order of elements, {classifier: (header, {name: line}, [order of names])}, other lines)."""
    order, blocks, rest = [], {}, []
    cur = None
    for line in text.splitlines():
        if cur is None:
            m = HEAD.match(line)
            if m and line.rstrip().endswith("{"):
                cur = m.group(3)
                blocks[cur] = (line, {}, [])
                order.append(("block", cur))
                continue
            order.append(("line", line))
            rest.append(line)
        else:
            if line.strip() == "}":
                cur = None
                continue
            if not line.strip():
                continue
            name = line.split(":")[0].strip() if ":" in line else line.strip()
            blocks[cur][1][name] = line
            blocks[cur][2].append(name)
    return order, blocks, rest


def merge_value(o, a, b):
    if a == b:
        return a, False
    if a == o:
        return b, False
    if b == o:
        return a, False
    return None, True


def merge(O, A, B):
    oo, ob, orest = parse(O)
    ao, ab, arest = parse(A)
    bo, bb, brest = parse(B)
    out, conflicts = [], 0

    def block(name):
        nonlocal conflicts
        o, a, b = ob.get(name), ab.get(name), bb.get(name)
        if a is None or b is None:               # removed on one side
            other = b if a is None else a
            if o is not None and other is not None and other[1] != o[1]:
                conflicts += 1
                return [f"<<<<<<< ours: {'removed' if a is None else 'changed'} {name}",
                        *(([a[0], *a[1].values(), "}"]) if a else []), "=======",
                        *(([b[0], *b[1].values(), "}"]) if b else []), f">>>>>>> theirs"]
            if o is not None:                     # removed on one side, unchanged on the other → remove
                return []
            src = a or b                          # new on one side
            return [src[0], *src[1].values(), "}"]
        om = o[1] if o else {}
        names = list(a[2]) + [n for n in b[2] if n not in a[2]]
        lines = [a[0]]
        for n in names:
            v, conflict = merge_value(om.get(n), a[1].get(n), b[1].get(n))
            if conflict:
                conflicts += 1
                lines += ["<<<<<<< ours", a[1].get(n) or f"'(removed {n})", "=======",
                          b[1].get(n) or f"'(removed {n})", ">>>>>>> theirs"]
            elif v is not None:
                lines.append(v)
        return lines + ["}"]

    emitted = set()
    oset, bset = set(orest), set(brest)

    removed_by_them = oset - bset
    for kind, x in ao:
        if kind == "block":
            out += block(x)
            emitted.add(x)
        elif x.strip() == "@enduml":
            for kind2, y in bo:                    # new classifiers and lines of "their" version
                if kind2 == "block" and y not in ab and y not in emitted:
                    out += block(y)
                    emitted.add(y)
                elif kind2 == "line" and y not in oset and y not in set(arest) and y.strip():
                    out.append(y)
            out.append(x)
        elif x not in removed_by_them:
            out.append(x)
    for name in ob:                                # a classifier removed by us and changed by them
        if name not in ab and name in bb and name not in emitted:
            out += block(name)
    return "\n".join(out) + "\n", conflicts


def main():
    O, A, B = (Path(p).read_text(encoding="utf-8") for p in sys.argv[1:4])
    result, conflicts = merge(O, A, B)
    Path(sys.argv[2]).write_text(result, encoding="utf-8")
    return 1 if conflicts else 0


if __name__ == "__main__":
    sys.exit(main())

"""Exercise 5.3-5. Dependency cycles on the context map (the format of listing 5.10).

  python solutions/ch05/5.3/context_cycles.py <map.puml> [...]

Conventions for dependency labels "D ..> U : \"<label>\"":
  * a label with the words "event <Name>" is an ASYNCHRONOUS dependency: D consumes an event of U;
  * the rest are SYNCHRONOUS: D calls U and waits for the reply;
  * "event" without a name after it is a label error (the contract cannot be checked).
Verdicts:
  a cycle of synchronous edges only                — INADMISSIBLE (deadlock, joint release);
  a cycle with synchronous and asynchronous edges  — admissible if it has at least one asynchronous edge
                                                     AND the synchronous part forms no cycle by itself (edges are shown);
  a cycle of asynchronous edges only               — technically admissible; a warning about an event cycle
                                                     (idempotency and a termination condition are needed).
"""
import re
import sys
from pathlib import Path

COMPONENT = re.compile(r'^\s*component\s+"([^"\\]+)[^"]*"\s+as\s+(\w+)')
DEPENDENCY = re.compile(r'^\s*(\w+)\s+\.\.>\s+(\w+)\s*(?::\s*"?([^"]*)"?)?')


def load(path):
    names, edges, errors = {}, [], []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if m := COMPONENT.match(line):
            names[m.group(2)] = m.group(1)
        elif m := DEPENDENCY.match(line):
            a, b, label = m.group(1), m.group(2), (m.group(3) or "").strip()
            event = re.search(r"\bevent\b\s*:?\s*([A-Z]\w+)", label)
            if re.search(r"\bevent\b", label) and not event:
                errors.append(f"{a} ..> {b}: «event» without a name")
            edges.append((a, b, "asynchronous" if event else "synchronous", event.group(1) if event else label))
    return names, edges, errors


def simple_cycles(edges):
    graph = {}
    for i, (a, b, *_rest) in enumerate(edges):
        graph.setdefault(a, []).append((b, i))
    found = []

    def walk(start, node, path, visited):
        for nxt, i in graph.get(node, []):
            if nxt == start:
                found.append(path + [i])
            elif nxt > start and nxt not in visited:   # each cycle once, from the smallest vertex
                walk(start, nxt, path + [i], visited | {nxt})

    for start in sorted(graph):
        walk(start, start, [], {start})
    return found


def classify(cycle, edges):
    kinds = [edges[i][2] for i in cycle]
    if all(k == "synchronous" for k in kinds):
        return "INADMISSIBLE (synchronous)"
    if all(k == "asynchronous" for k in kinds):
        return "event cycle: admissible, check idempotency and termination"
    return "admissible: the synchronous cycle is broken by an event"


def analyse(path):
    names, edges, errors = load(path)
    cycles = simple_cycles(edges)
    print(f"{Path(path).name}: contexts and systems {len(names)}, dependencies {len(edges)} "
          f"(asynchronous {sum(e[2] == 'asynchronous' for e in edges)}), cycles {len(cycles)}")
    for e in errors:
        print("   [label] " + e)
    bad = 0
    for c in cycles:
        verdict = classify(c, edges)
        bad += verdict.startswith("INADMISSIBLE")
        route = " → ".join(names.get(edges[i][0], edges[i][0]) for i in c) + " → " + names.get(edges[c[0]][0], "")
        print(f"   [{verdict}] {route}")
        for i in c:
            a, b, kind, label = edges[i]
            print(f"        {names.get(a, a)} ..> {names.get(b, b)}: {kind}: {label}")
    return bad + len(errors)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(1 if sum(analyse(p) for p in sys.argv[1:]) else 0)

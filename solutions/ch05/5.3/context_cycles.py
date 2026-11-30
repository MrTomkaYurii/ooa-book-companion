"""Завдання 5.3-5. Цикли залежностей на мапі контекстів (формат лістингу 5.10).

  python solutions/ch05/5.3/context_cycles.py <мапа.puml> [...]

Угоди щодо підписів залежностей «D ..> U : "<підпис>"»:
  * підпис зі словом «подія <Назва>» — АСИНХРОННА залежність: D споживає подію U;
  * решта — СИНХРОННА: D викликає U і чекає відповіді;
  * «подія» без назви після слова — помилка підпису (неможливо перевірити контракт).
Висновки:
  цикл лише із синхронних дуг                     — НЕПРИПУСТИМИЙ (взаємне блокування, спільний випуск);
  цикл, де синхронні дуги є, але є й асинхронні   — допустимий, якщо в ньому є принаймні одна асинхронна дуга
                                                    І синхронна частина сама циклу не утворює (звіт показує дуги);
  цикл лише з асинхронних дуг                     — допустимий технічно; попередження про подійний цикл
                                                    (потрібні ідемпотентність і умова завершення).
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
            event = re.search(r"поді[яї]\s*:?\s*([А-ЯІЇЄҐ][\wʼ’]+)", label)
            if re.search(r"поді[яї]", label) and not event:
                errors.append(f"{a} ..> {b}: «подія» без назви")
            edges.append((a, b, "асинхронна" if event else "синхронна", event.group(1) if event else label))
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
            elif nxt > start and nxt not in visited:   # кожен цикл — один раз, від найменшої вершини
                walk(start, nxt, path + [i], visited | {nxt})

    for start in sorted(graph):
        walk(start, start, [], {start})
    return found


def classify(cycle, edges):
    kinds = [edges[i][2] for i in cycle]
    if all(k == "синхронна" for k in kinds):
        return "НЕПРИПУСТИМИЙ (синхронний)"
    if all(k == "асинхронна" for k in kinds):
        return "подійний цикл: допустимий, перевірити ідемпотентність і завершення"
    return "допустимий: синхронний цикл розірвано подією"


def analyse(path):
    names, edges, errors = load(path)
    cycles = simple_cycles(edges)
    print(f"{Path(path).name}: контекстів і систем {len(names)}, залежностей {len(edges)} "
          f"(асинхронних {sum(e[2] == 'асинхронна' for e in edges)}), циклів {len(cycles)}")
    for e in errors:
        print("   [підпис] " + e)
    bad = 0
    for c in cycles:
        verdict = classify(c, edges)
        bad += verdict.startswith("НЕ")
        route = " → ".join(names.get(edges[i][0], edges[i][0]) for i in c) + " → " + names.get(edges[c[0]][0], "")
        print(f"   [{verdict}] {route}")
        for i in c:
            a, b, kind, label = edges[i]
            print(f"        {names.get(a, a)} ..> {names.get(b, b)}: {kind}: {label}")
    return bad + len(errors)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(1 if sum(analyse(p) for p in sys.argv[1:]) else 0)

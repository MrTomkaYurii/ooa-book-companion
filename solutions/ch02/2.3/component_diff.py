"""Завдання 2.3-3. Семантичне порівняння діаграм компонентів PlantUML: надані й потрібні інтерфейси, залежності.

  python solutions/ch02/2.3/component_diff.py <стара.puml> <нова.puml>

Розпізнає нотацію contexts.puml (рис. 2.15):
  component "Назва" as K       interface "Назва" as I
  K -up- I                     — K НАДАЄ I (лінія без стрілки між компонентом і інтерфейсом)
  K ..> I : <<use>>            — K ПОТРЕБУЄ I
  K ..> M : <<підписка>> Подія — K залежить від події, яку публікує M
Класифікація (з погляду наявних клієнтів і розгортання):
  СУМІСНА   — новий наданий інтерфейс; зняття потреби; новий компонент; нова підписка на наявного публікатора;
  МІГРАЦІЯ  — нова потреба в інтерфейсі, який хтось надає (змінюється порядок розгортання, потрібні контрактні тести);
  НЕСУМІСНА — інтерфейс, який хтось потребує, більше не надається; нова потреба без постачальника;
              видалено компонент, від якого залежать інші; перенесення інтерфейсу до іншого компонента.
"""
import re
import sys
from pathlib import Path

DECL = re.compile(r'^\s*(component|interface|queue)\s+"([^"]+)"\s+as\s+(\w+)')
PROV = re.compile(r"^\s*(\w+)\s+-(?:up|down|left|right)?-\s+(\w+)\s*$")
USE = re.compile(r"^\s*(\w+)\s+\.\.>\s+(\w+)\s*:\s*<<\s*use\s*>>")
SUB = re.compile(r"^\s*(\w+)\s+\.\.>\s+(\w+)\s*:\s*<<\s*підписка\s*>>\s*(\S+)")


def parse(path):
    names, kinds = {}, {}
    provides, requires, subs = set(), set(), set()
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if (m := DECL.match(line)):
            kinds[m.group(3)], names[m.group(3)] = m.group(1), m.group(2)
    n = lambda a: names.get(a, a)  # noqa: E731
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if (m := PROV.match(line)) and {kinds.get(m.group(1)), kinds.get(m.group(2))} == {"component", "interface"}:
            c, i = (m.group(1), m.group(2)) if kinds[m.group(1)] == "component" else (m.group(2), m.group(1))
            provides.add((n(c), n(i)))
        elif (m := USE.match(line)) and kinds.get(m.group(2)) == "interface":
            requires.add((n(m.group(1)), n(m.group(2))))
        elif (m := SUB.match(line)):
            subs.add((n(m.group(1)), n(m.group(2)), m.group(3)))
    comps = {names[a] for a, k in kinds.items() if k == "component"}
    return comps, provides, requires, subs


def diff(old, new):
    c1, p1, r1, s1 = parse(old)
    c2, p2, r2, s2 = parse(new)
    out = []
    постачальник2 = {i: c for c, i in p2}
    потребують1 = {}
    for c, i in r1 | r2:
        потребують1.setdefault(i, set()).add(c)
    for c in sorted(c2 - c1):
        out.append(("СУМІСНА", f"додано компонент {c}"))
    for c in sorted(c1 - c2):
        залежні = sorted({x for x, i in r1 if (c, i) in p1} | {x for x, m, _ in s1 if m == c})
        out.append(("НЕСУМІСНА" if залежні else "СУМІСНА",
                    f"видалено компонент {c}" + (f"; від нього залежать: {', '.join(залежні)}" if залежні else "")))
    for c, i in sorted(p2 - p1):
        старий = next((x for x, j in p1 if j == i), None)
        if старий and старий != c:
            out.append(("НЕСУМІСНА", f"інтерфейс {i} перенесено: {старий} → {c} (клієнти мають змінити адресу/залежність)"))
        else:
            out.append(("СУМІСНА", f"{c} надає новий інтерфейс {i}"))
    for c, i in sorted(p1 - p2):
        if any(j == i for _, j in p2):
            continue                                                     # уже враховано як перенесення
        клієнти = sorted(x for x, j in r2 if j == i)
        out.append(("НЕСУМІСНА" if клієнти else "СУМІСНА",
                    f"{c} більше не надає {i}" + (f"; його потребують: {', '.join(клієнти)}" if клієнти else "")))
    for c, i in sorted(r2 - r1):
        if i in постачальник2:
            out.append(("МІГРАЦІЯ", f"{c} тепер потребує {i} (надає {постачальник2[i]}): порядок розгортання, "
                                    f"контрактні тести"))
        else:
            out.append(("НЕСУМІСНА", f"{c} потребує {i}, але жоден компонент його не надає"))
    for c, i in sorted(r1 - r2):
        out.append(("СУМІСНА", f"{c} більше не потребує {i}"))
    for c, m, e in sorted(s2 - s1):
        out.append(("СУМІСНА" if m in c2 else "НЕСУМІСНА", f"{c} підписався на подію {e} від {m}"))
    for c, m, e in sorted(s1 - s2):
        out.append(("СУМІСНА", f"{c} відписався від події {e} від {m}"))
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    old, new = sys.argv[1], sys.argv[2]
    changes = diff(old, new)
    print(f"Порівняння діаграм компонентів: {Path(old).name} → {Path(new).name}")
    for lvl, text in changes:
        print(f"  [{lvl:<9}] {text}")
    counts = {lvl: sum(1 for x, _ in changes if x == lvl) for lvl in ("СУМІСНА", "МІГРАЦІЯ", "НЕСУМІСНА")}
    print("Підсумок: " + "; ".join(f"{k.lower()} — {v}" for k, v in counts.items()))
    return 1 if counts["НЕСУМІСНА"] else 0


if __name__ == "__main__":
    sys.exit(main())

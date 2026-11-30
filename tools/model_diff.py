"""Семантичне порівняння двох версій моделі предметної області в PlantUML.

На відміну від построкового `git diff`, порівнює елементи моделі: класифікатори, атрибути
(з типами й кратностями), літерали переліків і асоціації (з кратностями), і класифікує
кожну зміну за впливом на дані та код:
  СУМІСНА   — наявні дані й клієнти не потребують змін;
  МІГРАЦІЯ  — потрібна міграція даних або доопрацювання коду;
  НЕСУМІСНА — видалення або звуження: ламає наявні дані чи клієнтів.

Використання:  python tools/model_diff.py <стара.puml> <нова.puml>
Код повернення: 0 — немає несумісних змін, 1 — є несумісні.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from check_domain_model import parse  # noqa: E402

ATTR_RE = re.compile(r"^(/?)([^\s:]+)\s*:\s*([^\s\[]+)\s*(\[[^\]]+\])?")


def bounds(mult):
    """'0..1' -> (0, 1); '*' -> (0, inf); None -> (1, 1)."""
    if not mult:
        return 1, 1
    mult = mult.strip("[] ")
    parts = mult.split("..")
    lo = 0 if parts[0] == "*" else int(parts[0])
    up = parts[-1]
    return lo, float("inf") if up == "*" else int(up)


def model(path):
    classes, kinds, members, assocs = parse(path)
    attrs, literals = {}, {}
    for c in classes:
        if kinds[c] == "enum":
            literals[c] = set(members[c])
            continue
        for m in members[c]:
            a = ATTR_RE.match(m)
            if a:
                attrs[(c, a.group(1) + a.group(2))] = (a.group(3), a.group(4) or "")
    links = {}
    for left, m1, _arrow, m2, right, name in assocs:
        links[(left, right, (name or "").strip(" <>"))] = (m1, m2)
    return kinds, attrs, literals, links


def widening(old, new):
    (lo1, up1), (lo2, up2) = bounds(old), bounds(new)
    if (lo1, up1) == (lo2, up2):
        return None
    return lo2 <= lo1 and up2 >= up1


def diff(old_path, new_path):
    k1, a1, l1, s1 = model(old_path)
    k2, a2, l2, s2 = model(new_path)
    changes = []
    for c in sorted(k2.keys() - k1.keys()):
        changes.append(("СУМІСНА", f"додано класифікатор {c} («{k2[c]}»)"))
    for c in sorted(k1.keys() - k2.keys()):
        changes.append(("НЕСУМІСНА", f"видалено класифікатор {c}"))
    for key in sorted(a2.keys() - a1.keys()):
        if key[0] not in k1:
            continue  # атрибути нового класифікатора вже враховано
        typ, mult = a2[key]
        optional = bounds(mult)[0] == 0 or key[1].startswith("/")
        changes.append(("СУМІСНА" if optional else "МІГРАЦІЯ",
                        f"{key[0]}: додано атрибут {key[1]} : {typ}{' ' + mult if mult else ''}"
                        + ("" if optional else " (обовʼязковий)")))
    for key in sorted(a1.keys() - a2.keys()):
        if key[0] in k2:
            changes.append(("НЕСУМІСНА", f"{key[0]}: видалено атрибут {key[1]}"))
    for key in sorted(a1.keys() & a2.keys()):
        (t1, m1), (t2, m2) = a1[key], a2[key]
        if t1 != t2:
            changes.append(("МІГРАЦІЯ", f"{key[0]}.{key[1]}: тип {t1} → {t2}"))
        w = widening(m1, m2)
        if w is not None:
            changes.append(("СУМІСНА" if w else "НЕСУМІСНА",
                            f"{key[0]}.{key[1]}: кратність {m1 or '[1]'} → {m2 or '[1]'}"))
    for c in sorted(l1.keys() & l2.keys()):
        for lit in sorted(l2[c] - l1[c]):
            changes.append(("СУМІСНА", f"{c}: додано літерал {lit} (перевірте вичерпні розгалуження в коді)"))
        for lit in sorted(l1[c] - l2[c]):
            changes.append(("НЕСУМІСНА", f"{c}: видалено літерал {lit}"))
    for key in sorted(s2.keys() - s1.keys()):
        m1, m2 = s2[key]
        optional = bounds(m1)[0] == 0 and bounds(m2)[0] == 0
        changes.append(("СУМІСНА" if optional else "МІГРАЦІЯ",
                        f"додано асоціацію {key[0]} \"{m1}\" — \"{m2}\" {key[1]} : {key[2]}"))
    for key in sorted(s1.keys() - s2.keys()):
        changes.append(("НЕСУМІСНА", f"видалено асоціацію {key[0]} — {key[1]} : {key[2]}"))
    for key in sorted(s1.keys() & s2.keys()):
        for end, old, new in ((key[0], s1[key][0], s2[key][0]), (key[1], s1[key][1], s2[key][1])):
            w = widening(old, new)
            if w is not None:
                changes.append(("СУМІСНА" if w else "НЕСУМІСНА",
                                f"асоціація «{key[2]}»: кратність біля {end} {old} → {new}"))
    return changes


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    old, new = sys.argv[1], sys.argv[2]
    changes = diff(old, new)
    print(f"Порівняння моделей: {Path(old).name} → {Path(new).name}")
    if not changes:
        print("Змін у моделі немає (зміни лише у форматуванні чи коментарях).")
    for level, text in changes:
        print(f"  [{level:<9}] {text}")
    counts = {lvl: sum(1 for x, _ in changes if x == lvl) for lvl in ("СУМІСНА", "МІГРАЦІЯ", "НЕСУМІСНА")}
    print("Підсумок: " + "; ".join(f"{k.lower()} — {v}" for k, v in counts.items()))
    return 1 if counts["НЕСУМІСНА"] else 0


if __name__ == "__main__":
    sys.exit(main())

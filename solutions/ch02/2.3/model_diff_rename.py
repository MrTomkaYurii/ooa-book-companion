"""Завдання 2.3-2. model_diff.py з розпізнаванням перейменувань.

  python solutions/ch02/2.3/model_diff_rename.py <стара.puml> <нова.puml>

Два механізми:
  1) явна анотація в новій версії моделі — коментар PlantUML
        ' @rename Продавець.мінімальнаСума -> Продавець.мінімальнаСумаЗамовлення
        ' @rename Курʼєр -> Кур’єр
     Пара «видалено + додано» замінюється однією зміною рівня МІГРАЦІЯ («перейменовано»):
     дані зберігаються, але код і схема потребують міграції;
  2) евристика для неанотованих змін: видалений і доданий атрибут того самого класу з тим самим типом і
     кратністю та схожими назвами (difflib ≥ 0.6), або видалений і доданий класифікатор з ≥ 70 % спільних
     атрибутів. Евристика лише ПІДКАЗУЄ: рівень НЕСУМІСНА зберігається, до тексту додається
     «ймовірно перейменування … — підтвердіть анотацією @rename». Так евристика не може приховати справжнє
     видалення (хибно позитивний результат був би небезпечнішим за хибно негативний).
Код повернення: 0 — немає несумісних змін, 1 — є несумісні.
"""
import difflib
import re
import sys
from pathlib import Path

КОРІНЬ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(КОРІНЬ / "tools"))
import model_diff as md  # noqa: E402

RENAME_RE = re.compile(r"^\s*'\s*@rename\s+(\S+)\s*->\s*(\S+)\s*$", re.M)


def схожі(a, b, поріг=0.6):
    return difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio() >= поріг


def diff_with_renames(old_path, new_path):
    явні = dict(RENAME_RE.findall(Path(new_path).read_text(encoding="utf-8")))
    k1, a1, _, s1 = md.model(old_path)
    k2, a2, _, s2 = md.model(new_path)
    сирі = md.diff(old_path, new_path)
    out, використано = [], set()

    # перейменування класифікаторів: явні або за спільними атрибутами
    removed_c = sorted(k1.keys() - k2.keys())
    added_c = sorted(k2.keys() - k1.keys())
    пари_класів = {}
    for old in removed_c:
        if old in явні and явні[old] in added_c:
            пари_класів[old] = (явні[old], True)
            continue
        attrs_old = {n for c, n in a1 if c == old}
        for new in added_c:
            attrs_new = {n for c, n in a2 if c == new}
            if attrs_old and len(attrs_old & attrs_new) / len(attrs_old | attrs_new) >= 0.7:
                пари_класів[old] = (new, False)
                break
    for old, (new, явне) in пари_класів.items():
        використано |= {f"видалено класифікатор {old}", f"додано класифікатор {new} "}
        if явне:
            out.append(("МІГРАЦІЯ", f"перейменовано класифікатор {old} → {new} (@rename)"))
        else:
            out.append(("НЕСУМІСНА", f"видалено класифікатор {old} — ймовірно перейменування на {new} "
                                     f"(спільних атрибутів ≥ 70 %); підтвердіть анотацією @rename"))

    # асоціації, що змінилися лише через перейменування класу кінця
    заміна = {o: n for o, (n, _) in пари_класів.items()}
    for (l, r, name) in s1.keys() - s2.keys():
        mapped = (заміна.get(l, l), заміна.get(r, r), name)
        if mapped == (l, r, name) or mapped not in s2:
            continue
        явне = any(пари_класів[x][1] for x in (l, r) if x in пари_класів)
        використано.add(f"видалено асоціацію {l} — {r} : {name}")
        if явне:
            використано.add(f'додано асоціацію {mapped[0]} "')
            if s1[(l, r, name)] != s2[mapped]:
                out.append(("МІГРАЦІЯ", f"асоціація «{name}»: кратності {s1[(l, r, name)]} → {s2[mapped]}"))
        else:
            out.append(("НЕСУМІСНА", f"видалено асоціацію {l} — {r} : {name} — наслідок ймовірного "
                                     f"перейменування класу ({mapped[0]} — {mapped[1]})"))

    # перейменування атрибутів у класах, що існують в обох версіях
    removed_a = [k for k in a1.keys() - a2.keys() if k[0] in k2]
    added_a = [k for k in a2.keys() - a1.keys() if k[0] in k1]
    for (c, old) in sorted(removed_a):
        new_key = явні.get(f"{c}.{old}")
        if new_key and tuple(new_key.split(".", 1)) in added_a:
            n = new_key.split(".", 1)[1]
            використано |= {f"{c}: видалено атрибут {old}", f"{c}: додано атрибут {n} "}
            зміна_типу = a1[(c, old)][0] != a2[(c, n)][0]
            out.append(("МІГРАЦІЯ", f"{c}: перейменовано атрибут {old} → {n} (@rename)"
                        + (f"; тип {a1[(c, old)][0]} → {a2[(c, n)][0]}" if зміна_типу else "")))
            continue
        кандидати = [n for (c2, n) in added_a if c2 == c and a2[(c, n)] == a1[(c, old)] and схожі(old, n)]
        if кандидати:
            використано.add(f"{c}: видалено атрибут {old}")
            out.append(("НЕСУМІСНА", f"{c}: видалено атрибут {old} — ймовірно перейменування на {кандидати[0]} "
                                     f"(той самий тип і кратність, схожа назва); підтвердіть анотацією @rename"))
    for lvl, text in сирі:
        if any(text.startswith(u) or text == u.strip() for u in використано):
            continue
        out.append((lvl, text))
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    old, new = sys.argv[1], sys.argv[2]
    changes = diff_with_renames(old, new)
    print(f"Порівняння моделей: {Path(old).name} → {Path(new).name}")
    for lvl, text in changes:
        print(f"  [{lvl:<9}] {text}")
    counts = {lvl: sum(1 for x, _ in changes if x == lvl) for lvl in ("СУМІСНА", "МІГРАЦІЯ", "НЕСУМІСНА")}
    print("Підсумок: " + "; ".join(f"{k.lower()} — {v}" for k, v in counts.items()))
    return 1 if counts["НЕСУМІСНА"] else 0


if __name__ == "__main__":
    sys.exit(main())

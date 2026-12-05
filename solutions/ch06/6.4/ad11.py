"""Завдання 6.4-1. Правило АД11: доріжка дії збігається з ініціатором системної операції.

  python solutions/ch06/6.4/ad11.py [модель.act]

Назви дій на діаграмі («Підтвердити платіж») не збігаються з назвами операцій (платіжПідтверджено),
тому звʼязок задано явно у trace.json: мітка вузла -> операція, «система» (дію виконує платформа сама)
або «поза системою» (фізична дія, доріжку не перевіряємо). Ініціатор операції береться з контрактів
(поле «актор»), тобто з тієї самої табл. 6.16, а не з trace.json.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from activity_check_uk import parse  # noqa: E402

TRACE = json.loads((HERE / "trace.json").read_text(encoding="utf-8"))
CONTRACTS = ROOT / "chapters/ch06/code/p62-uk/contracts_v2.ct"
SYSTEM_LANE = "Платформа"


def actors(path=CONTRACTS):
    out, op = {}, None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = re.match(r"операція\s+([^\s(]+)", line)
        if m:
            op = m.group(1)
        m = re.match(r"\s+актор:\s*(.+)", line)
        if m and op:
            name = m.group(1).strip()
            out[op] = SYSTEM_LANE if name.startswith("Таймер") else name
    return out


def check(path):
    model, who, found = parse(path), actors(), []
    for nid in model["order"]:
        node = model["nodes"][nid]
        if node["kind"] not in ("дія", "подіяЧасу", "подіяСигналу"):
            continue
        label, lane = node["label"], model["parts"].get(nid, "—")
        if label not in TRACE:
            found.append(f"[АД11] «{label}»: немає запису про відповідність операції (попередження)")
            continue
        target = TRACE[label]
        if target == "поза системою":
            continue
        want = SYSTEM_LANE if target == "система" else who.get(target)
        if want is None:
            found.append(f"[АД11] «{label}»: операції {target} немає в контрактах")
        elif lane != want:
            found.append(f"[АД11] «{label}»: доріжка «{lane}», а ініціатор {target} — «{want}»")
    return found


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.path.insert(0, str(ROOT / "chapters/ch06/code/p64-uk"))
    import mutate_behavior as mb

    source = ROOT / "chapters/ch06/code/p61-uk/order_process_v2.act"
    if len(sys.argv) > 1:
        print("\n".join(check(sys.argv[1])) or "АД11: зауважень 0")
        sys.exit()
    print(f"Еталон v2: зауважень АД11 {len(check(source))}")
    folder = HERE / "act_mutants"
    folder.mkdir(exist_ok=True)
    text = source.read_text(encoding="utf-8")
    for mid, cat, desc, mutate in mb.ACT:
        path = folder / f"{mid}.act"
        path.write_text(mutate(text), encoding="utf-8", newline="\n")
        found = check(path)
        if found:
            print(f"{mid} ({cat}, {desc}):")
            for item in found:
                print("   " + item)

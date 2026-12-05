"""Завдання 6.3-2. Порівняння дій переходів v5 і v6 та скасування під час «Виконання».

  python solutions/ch06/6.3/diff_actions.py

Крок порівнюється за набором назв дій (без позиції entry/exit/перехід, бо ієрархія законно змінює її).
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from hsm_uk import Machine, run_scenario  # noqa: E402
from model_evolution_uk import parse_domain  # noqa: E402

P63 = ROOT / "chapters/ch06/code/p63-uk"
V5 = ROOT / "chapters/ch05/code/p54-uk/order_states_v5.puml"
V6 = P63 / "order_states_v6.puml"
DOMAIN = ROOT / "chapters/ch06/code/p62-uk/domain_v5.puml"
STATUSES = set(parse_domain(DOMAIN)["enums"]["СтатусЗамовлення"])


def effects(entry):
    return sorted(a.split("/", 1)[1] for a in entry["дії"] if "/" in a and not a.startswith("перервано"))


def steps(path, sc):
    run = run_scenario(Machine(path), sc, STATUSES)
    return [e for e in run.events_log if e["джерело"] == "пул"]


def compare(a_path, b_path, files):
    total = 0
    for f in files:
        sc = json.loads(f.read_text(encoding="utf-8"))
        for x, y in zip(steps(a_path, sc), steps(b_path, sc)):
            ex, ey = effects(x), effects(y)
            if ex != ey:
                total += 1
                print(f"      {f.stem}: {x['подія']}: лише A {sorted(set(ex) - set(ey)) or '—'}; "
                      f"лише B {sorted(set(ey) - set(ex)) or '—'}")
    return total


def scenario(name, title, payment, events):
    f = HERE / f"{name}.json"
    body = {"назва": title, "контекст": {"спосібОплати": payment}, "події": events}
    f.write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return f


files = sorted(P63.glob("ш*.json"))
cash = scenario("с_готівка_скасування", "готівкове замовлення скасовано під час виконання", "готівка",
                [[0, "оформити"], [3, "продавецьПрийняв"], [5, "прийнятиПризначення"], [8, "скасувати"]])
late = scenario("с_пізнє_прийняття", "курʼєр приймає призначення через 1 хв після скасування", "картка",
                [[0, "оформити"], [2, "платіжПідтверджено"], [5, "продавецьПрийняв"], [8, "скасувати"],
                 [9, "прийнятиПризначення"]])
print(f"== 1. v5 (A) і v6 (B) на {len(files)} сценаріях книги")
n = compare(V5, V6, files)
print(f"   кроків з різними діями: {n}")
print("== 2. Готівка + скасування під час виконання")
n = compare(V5, V6, [cash])
print(f"   кроків з різними діями: {n}")
last = steps(V6, json.loads(late.read_text(encoding="utf-8")))[-1]
print(f"== 3. v6: прийнятиПризначення після скасування → {last['результат']}; статус «{last['після']}»; "
      f"дій {len(last['дії'])}")

text = V6.read_text(encoding="utf-8")
old = "Виконання --> скасовано : скасувати / компенсуватиПродавцю; звільнитиКурʼєра; повернутиКошти\n"
assert text.count(old) == 1
new = ("Виконання --> скасовано : скасувати [спосібОплати <> готівка] / компенсуватиПродавцю; звільнитиКурʼєра; повернутиКошти\n"
       "Виконання --> скасовано : скасувати [спосібОплати = готівка] / компенсуватиПродавцю; звільнитиКурʼєра\n")
fixed = HERE / "order_states_v6_fix.puml"
fixed.write_text(text.replace(old, new), encoding="utf-8", newline="\n")
print("== 4. Виправлення: два переходи з умовами за способом оплати")
n = compare(V5, fixed, files + [cash, late])
print(f"   v5 ↔ v6fix на {len(files) + 2} сценаріях: кроків з різними діями {n}")
for command in (["check", fixed], ["diff", V6, fixed, *files]):
    r = subprocess.run([sys.executable, str(ROOT / "tools/hsm_uk.py"), *map(str, command), "--model", str(DOMAIN)],
                       capture_output=True, encoding="utf-8")
    print(f"   hsm {command[0]}: " + r.stdout.strip().splitlines()[-1])

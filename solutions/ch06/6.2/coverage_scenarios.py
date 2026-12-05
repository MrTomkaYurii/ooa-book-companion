"""Завдання 6.2-2. Два сценарії для непокритих переходів автомата v5 і таблиця покриття.

  python solutions/ch06/6.2/coverage_scenarios.py

Нові сценарії: с7 — клієнт скасовує неоплачене замовлення (створено → скасовано за «скасувати»);
с8 — готівкове замовлення скасовує оператор у стані «готово». Для с8 перевіряється, що курʼєра звільнено
і що платіж-повернення не створено (кількість обʼєктів не зростає).
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P62 = ROOT / "chapters/ch06/code/p62-uk"
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
from model_evolution_uk import parse_sm  # noqa: E402

load = lambda n: json.loads((P62 / n).read_text(encoding="utf-8"))
base = load("с6_оператор.json")
segment = lambda sc, ssd: json.loads(json.dumps(next(s for s in sc["сегменти"] if s["ssd"] == ssd)))
order = segment(base, "ssd_uc1.puml")
step = lambda op, expect="успіх", **args: {"оп": op, "арг": args, "очікування": expect}

s7 = {k: v for k, v in base.items() if k != "сегменти"}
s7["назва"] = "UC5: клієнт скасовує неоплачене замовлення"
s7["сегменти"] = [order, {"ssd": "ssd_uc5.puml", "кроки": [step("скасуватиЗамовлення", замовлення="@з1")]}]

s8 = {k: v for k, v in base.items() if k != "сегменти"}
s8["назва"] = "UC5 2б: готівкове замовлення скасовує оператор у стані «готово»"
cash = segment(base, "ssd_uc1.puml")
cash["кроки"][0]["арг"]["спосібОплати"] = "СпосібОплати::готівка"
whole = load("с2_готівка.json")
accept = segment(whole, "ssd_uc3_6.puml")
ready = segment(whole, "ssd_uc7_8.puml")
ready["кроки"] = [x for x in ready["кроки"] if x["оп"] == "позначитиГотовим"]
s8["сегменти"] = [cash, accept, ready, {"ssd": "ssd_uc5.puml", "кроки": [
    step("скасуватиЗамовлення", "відмова: П1_клієнтМожеСкасувати", замовлення="@з1"),
    step("скасуватиОператором", замовлення="@з1", причина="продавець не може передати замовлення")]}]
for name, sc in (("с7_скасування_неоплаченого.json", s7), ("с8_оператор_готово_готівка.json", s8)):
    sc["знімок"] = "snapshot0.json"
    (HERE / name).write_text(json.dumps(sc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
(HERE / "snapshot0.json").write_text((P62 / "snapshot0.json").read_text(encoding="utf-8"), encoding="utf-8", newline="\n")

SSD = ["ssd_uc1.puml", "ssd_uc2.puml", "ssd_uc3_6.puml", "ssd_uc4.puml", "ssd_uc5.puml", "ssd_uc7_8.puml"]
OLD = [P62 / f"с{x}.json" for x in ("1_картка", "2_готівка", "3_мінсума", "4_таймаут", "5_скасування", "6_оператор")]
NEW = [HERE / "с7_скасування_неоплаченого.json", HERE / "с8_оператор_готово_готівка.json"]
sm_path = ROOT / "chapters/ch05/code/p54-uk/order_states_v5.puml"


def run(scenarios, out):
    args = [sys.executable, "-I", str(ROOT / "tools/ssd_check_uk.py"), "--model", P62 / "domain_v5.puml", "--sm", sm_path,
            "--ocl", P62 / "delivery_v3.ocl", "--uc", ROOT / "chapters/ch04/code/p43-uk/uc_v3_client.puml",
            ROOT / "chapters/ch04/code/p43-uk/uc_v3_seller_courier.puml", "--specs",
            ROOT / "chapters/ch05/code/p54-uk/uc_specs_v3.md", "--contracts", P62 / "contracts_v2.ct", "--ssd",
            *[P62 / s for s in SSD], "--scenario", *scenarios, "--json", out]
    r = subprocess.run([str(x) for x in args], capture_output=True, encoding="utf-8")
    if not Path(out).exists():
        sys.exit(r.stdout[-2000:] + r.stderr[-2000:])
    return r.stdout, json.loads(Path(out).read_text(encoding="utf-8"))


text, data = run(OLD + NEW, HERE / "_all.json")
(HERE / "ssd_check_all.out.txt").write_text(text.replace(str(ROOT), "."), encoding="utf-8", newline="\n")
print(text[text.index("Сценарій с7"):].rstrip())
transitions = [(t["src"], t["dst"], t["event"], t["guard"]) for t in parse_sm(sm_path)["transitions"]
               if "[*]" not in (t["src"], t["dst"])]
pairs = sorted({(a, b) for a, b, _e, _g in transitions})
covered = {}
for title, scenarios in (("с1–с6", OLD), ("с1–с8", OLD + NEW)):
    out, _ = run(scenarios, HERE / "_part.json")
    got = set()
    for line in out.splitlines():
        cell = line.rsplit("|", 1)[-1].strip()
        if "→" in cell and "[*]" not in cell:
            got.add(tuple(cell.split("→")))
    covered[title] = got
for f in (HERE / "_all.json", HERE / "_part.json"):
    f.unlink()
print("\nПокриття пар станів автомата v5 (без псевдостанів):")
print(f"{'перехід':<36}{'с1–с6':<8}с1–с8")
for a, b in pairs:
    print(f"{a + ' → ' + b:<36}" + "".join(f"{'так' if (a, b) in covered[k] else '—':<8}" for k in covered))
print("разом: " + "; ".join(f"{k} — {len(v & set(pairs))} з {len(pairs)}" for k, v in covered.items()))
print(f"переходів автомата з урахуванням подій та умов: {len(transitions)}, пар станів: {len(pairs)}")

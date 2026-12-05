"""Exercise 6.1-6. An LLM builds an activity diagram of the process from the specifications.

FOR UKRAINIAN TEXT: the exercise was run on the Ukrainian artefacts, so inputs and output stay Ukrainian.

Завдання 6.1-6. LLM будує діаграму діяльності процесу за специфікаціями v3; перевірка activity_check.py.

  python solutions/ch06/6.1/llm_activity.py     — 3 прогони (кеш у runs/)

Щоб не перекладати вручну, у запиті задано текстовий формат .act з описом конструкцій і коротким
прикладом на іншій предметній області.
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from llm import ask, code_block  # noqa: E402

P54 = ROOT / "chapters/ch05/code/p54-uk"
FORMAT = """Формат .act (по одному оголошенню в рядку):
діяльність <Назва>; контекст Замовлення
вузол <id> <вид> "<мітка>"     вид: початковий | фінальний | фінальнийПотоку | дія | обʼєкт | рішення |
                                злиття | розгалуження | зʼєднання | подіяЧасу | подіяСигналу
доріжка <Назва>: <id>, <id>
потік <id> -> <id> [умова]      умова: атрибут = значення | атрибут <> значення | else
область <R>: <id>, <id>; перериває <id події> -> <id цілі>
Мітка обʼєктного вузла: «Замовлення [стан]».
Приклад (інша предметна область):
діяльність ВидачаКниги; контекст Замовлення
вузол п початковий
вузол а1 дія "Обрати книгу"
вузол р1 рішення
вузол а2 дія "Видати книгу"
вузол а3 дія "Відмовити"
вузол м1 злиття
вузол к фінальний
доріжка Читач: п, а1
доріжка Бібліотекар: р1, а2, а3, м1, к
потік п -> а1
потік а1 -> р1
потік р1 -> а2 [борг = немає]
потік р1 -> а3 [else]
потік а2 -> м1
потік а3 -> м1
потік м1 -> к"""
spec = (P54 / "uc_specs_v3.md").read_text(encoding="utf-8")
PROMPT = f"""Побудуй діаграму діяльності UML 2.5.1 процесу виконання замовлення (від оформлення до вручення,
зі скасуваннями й тайм-аутом оплати) за специфікаціями прецедентів. Атрибут замовлення спосібОплати має
значення картка, готівка, гаманець. Стани замовлення: створено, оплачено, готується, готово,
переданоКурʼєру, доставлено, скасовано.
{FORMAT}
Відповідь — лише модель у форматі .act в одному блоці ```.

{spec}"""

for seed in (1, 2, 3):
    rec = ask(HERE, f"act_s{seed}", PROMPT, seed=seed, num_predict=4000)
    f = HERE / "runs" / f"act_s{seed}.act"
    f.write_text(code_block(rec["content"]), encoding="utf-8", newline="\n")
    r = subprocess.run([sys.executable, str(ROOT / "tools/activity_check_uk.py"), str(f), "--domain",
                        str(P54 / "domain_v4.puml"), "--sm", str(P54 / "order_states_v5.puml")],
                       capture_output=True, encoding="utf-8")
    print(f"== прогін {seed} ({rec['eval_count']} токенів, {rec['done_reason']})")
    if r.returncode or "Підсумок" not in r.stdout:
        print("   інструмент не зміг прочитати модель: " + r.stderr.strip().splitlines()[-1][:200])
        continue
    for line in r.stdout.splitlines():
        if line.startswith(("Діяльність", "Гра", "[НІ", "[інфо] переходів", "Підсумок")):
            print("   " + line[:230])
        elif line.startswith("      ") and "ніколи не спрацьовує" not in line:
            print("   " + line[:200])
    text = f.read_text(encoding="utf-8")
    declared = set(re.findall(r"^вузол\s+(\S+)", text, re.M))
    used = {x for pair in re.findall(r"^потік\s+(\S+)\s*->\s*(\S+)", text, re.M) for x in pair}
    lanes = re.findall(r"^доріжка\s+([^:]+):", text, re.M)
    print(f"   вузлів без жодного потоку: {len(declared - used)}; доріжки: {', '.join(lanes) or 'немає'}")

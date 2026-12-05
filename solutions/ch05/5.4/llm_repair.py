"""Exercise 5.4-6. An LLM proposes repair variants for the cash inconsistency.

FOR UKRAINIAN TEXT: the experiment was run for the Ukrainian models and description.

Завдання 5.4-6. LLM пропонує варіанти ремонту неузгодженості щодо готівки.

  python solutions/ch05/5.4/llm_repair.py     — 3 прогони (кеш у runs/)

Вхід: модель предметної області v3, автомат версії 4 і опис неузгодженості. Порівняння з деревом рис. 5.17
виконується вручну (у запиті варіанти не названі); скрипт лише виводить відповіді.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from llm import ask  # noqa: E402

clean = lambda p: "\n".join(l for l in p.read_text(encoding="utf-8").splitlines()
                            if not l.lstrip().startswith(("'", "skinparam", "hide")) and "[hidden]" not in l)
PROMPT = f"""У моделях платформи замовлення та доставки їжі знайдено неузгодженість: глосарій визначає, що
курʼєр перевозить ОПЛАЧЕНІ замовлення, а перелічення СпосібОплати містить значення «готівка» (оплата під час
вручення). За автоматом станів замовлення не може потрапити в приготування без події платіжПідтверджено.
Запропонуй усі розумні варіанти ремонту. Для кожного: що саме змінюється (елементи моделі, автомата,
визначення), чи сумісна зміна з наявними даними, хто має ухвалити рішення. Познач часткові ремонти, які
усувають лише одну сторону суперечності. Відповідь стисло, нумерованим списком.

== Модель предметної області
{clean(ROOT / "chapters/ch05/code/p51/domain_v3.puml")}

== Автомат станів замовлення
{clean(ROOT / "chapters/ch04/code/p43-uk/order_states_v4.puml")}"""

for seed in (1, 2, 3):
    rec = ask(HERE, f"repair_s{seed}", PROMPT, seed=seed, num_predict=2500)
    print(f"===== прогін {seed} ({rec['eval_count']} токенів, {rec['done_reason']})")
    print(rec["content"].strip())

"""Exercise 4.4-4. A state machine from an LLM from the requirements.

FOR UKRAINIAN TEXT: the experiment was run for the Ukrainian text, so the inputs, prompts, rules and output below stay Ukrainian.

Завдання 4.4-4. Автомат станів від LLM з вимог версії 4; виконання специфікацій та історій підрозділу 4.3.

  python solutions/ch04/4.4/llm_sm_req.py     — 3 прогони (кеш у runs/)

У запиті — тексти системних вимог і перелік назв станів, подій та дій (інакше сценарії непорівнювані).
Псевдоніми станів розгортаються тією самою функцією, що й у завданні 3.3-5.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.path.insert(0, str(HERE.parents[1] / "ch03/3.3"))
sys.stdout.reconfigure(encoding="utf-8")
from llm import ask, code_block  # noqa: E402

P43 = ROOT / "chapters/ch04/code/p43-uk"
REQ = P43 / "requirements_v4.json"
req = json.loads(REQ.read_text(encoding="utf-8"))
source = (HERE.parents[1] / "ch03/3.3/llm_sm.py").read_text(encoding="utf-8")
namespace = {"re": re}
exec(source[source.index("def normalize("):source.index("def actions(")], namespace)
normalize = namespace["normalize"]

PROMPT = """Побудуй автомат станів UML замовлення платформи доставки їжі в PlantUML за системними вимогами.
Стани (саме ці назви): створено, оплачено, готується, готово, переданоКурʼєру, доставлено, скасовано.
Події (саме ці назви): платіжПідтверджено, продавецьПрийняв, продавецьПозначивГотовим, курʼєрЗабрав,
підтвердитиДоставку, скасувати, after(15 хв).
Дії (саме ці назви): зарезервуватиТовари, зняттяРезерву, повідомитиПродавця, повідомитиКлієнта, повернутиКошти,
компенсуватиПродавцю, призначитиКурʼєра, звільнитиКухню.
Синтаксис: «A --> B : подія [умова] / дія»; дії стану «state A : entry / дія» (також exit);
відкладена подія «state A : defer / подія». Відповідь — лише PlantUML в одному блоці ```.

Вимоги:
""" + "\n".join(f"{r['id']}: {r['текст']}" for r in req["системні_вимоги"])


def spec_check(kind, text_file, sm):
    out = subprocess.run([sys.executable, str(ROOT / "tools/spec_check_uk.py"), kind, str(text_file), str(REQ), str(sm),
                          str(P43 / "uc_v3_client.puml"), str(P43 / "uc_v3_seller_courier.puml")],
                         capture_output=True, encoding="utf-8")
    if out.returncode and not out.stdout:
        return "помилка засобу: " + out.stderr.strip().splitlines()[-1], []
    lines = out.stdout.splitlines()
    summary = next(x for x in lines if x.startswith("Виконання"))
    failed = [x.strip() for x in lines if x.strip().startswith("[НІ ]") and not re.match(r"\[НІ \] Д[СІ]\d", x.strip())]
    return summary.split(": ", 1)[1], failed


for seed in (1, 2, 3):
    rec = ask(HERE, f"smreq_s{seed}", PROMPT, seed=seed)
    text, aliases = normalize(code_block(rec["content"]))
    sm = HERE / "runs" / f"smreq_s{seed}.puml"
    sm.write_text(text, encoding="utf-8", newline="\n")
    print(f"== прогін {seed} (псевдонімів розгорнуто {aliases})")
    for label, kind, f in (("специфікації", "uc", P43 / "uc_specs_v2.md"),
                           ("історії", "stories", P43 / "stories_v2.feature")):
        summary, failed = spec_check(kind, f, sm)
        print(f"   {label}: {summary}")
        for x in failed:
            print("      " + x[:230])
print("== Еталон order_states_v4.puml")
for label, kind, f in (("специфікації", "uc", P43 / "uc_specs_v2.md"), ("історії", "stories", P43 / "stories_v2.feature")):
    print(f"   {label}: {spec_check(kind, f, P43 / 'order_states_v4.puml')[0]}")

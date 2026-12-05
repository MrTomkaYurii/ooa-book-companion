"""Завдання 3.1-6. LLM визначає профіль UML для DDD у XMI; перевірка Eclipse UML2.

  python solutions/ch03/3.1/llm_profile.py     — 3 прогони (кеш у runs/) і перевірка
"""
import sys
import tempfile
from pathlib import Path

ТУТ = Path(__file__).resolve().parent
sys.path.insert(0, str(ТУТ.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from javarun import run  # noqa: E402
from llm import ask, code_block  # noqa: E402

PROMPT = """Визнач профіль UML 2.5.1 з назвою ПрофільDDD для тактичного DDD у форматі XMI Eclipse UML2
(файл .profile.uml, кореневий елемент uml:Profile). Стереотипи:
- «КоріньАгрегату» розширює метаклас Class; тегове значення межаТранзакції : Boolean;
- «ОбʼєктЗначення» розширює метаклас DataType;
- «ПодіяПредметноїОбласті» розширює метаклас Class; тегове значення джерело : String;
- «ОбмеженийКонтекст» розширює метаклас Package; тегове значення команда : String.
Відповідь — лише XML в одному блоці ```, без пояснень."""

for seed in (1, 2, 3):
    rec = ask(ТУТ, f"profile_s{seed}", PROMPT, seed=seed)
    f = Path(tempfile.mkdtemp()) / f"profile_s{seed}.profile.uml"
    f.write_text(code_block(rec["content"]), encoding="utf-8")
    print(f"== прогін {seed} ({rec['eval_count']} токенів)")
    code, out, err = run([ТУТ / "CheckProfile.java"], [f, ТУТ.parents[2] / "chapters/ch02/code/frozen-uk/domain_v2.uml"])
    print(out if not code else err[-600:])

"""Exercise 5.3-6. An LLM looks for homonyms in the requirement texts of two services.

FOR UKRAINIAN TEXT: the experiment was run on Ukrainian requirement texts, so the inputs, prompt and output stay Ukrainian.

Завдання 5.3-6. LLM шукає омоніми в текстах вимог двох служб; порівняння з табл. 5.23.

  python solutions/ch05/5.3/llm_homonyms.py     — 3 прогони (кеш у runs/)

Тексти двох служб складено для досліду (файли requirements_logistics.txt і requirements_finance.txt):
вони природною мовою вживають слова табл. 5.23 у значеннях відповідних контекстів «Доставка» і «Платежі»,
не пояснюючи значень. Тому дослід перевіряє виявлення омонімії за вживанням, а не за визначеннями.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from llm import ask, code_block  # noqa: E402

logistics = (HERE / "requirements_logistics.txt").read_text(encoding="utf-8")
finance = (HERE / "requirements_finance.txt").read_text(encoding="utf-8")
PROMPT = f"""Нижче вимоги двох служб однієї платформи замовлення та доставки їжі. Знайди терміни, які обидві
служби вживають у РІЗНИХ значеннях. Для кожного вкажи значення в кожній службі й по одній цитаті з кожного
тексту (дослівно). Не включай термінів, значення яких збігається.
Відповідь — лише JSON-масив [{{"термін": "...", "логістика": "...", "фінанси": "...",
"цитата_логістики": "...", "цитата_фінансів": "..."}}] в блоці ```.

== Служба логістики
{logistics}
== Фінансова служба
{finance}"""

# табл. 5.23: терміни, що мають значення і в «Доставці», і в «Платежах», або наведені як конфлікт
TABLE = {"замовлення": "Доставка: доручення доставити; Платежі: призначення платежу, сума",
         "клієнт": "Доставка: одержувач; Платежі: платник",
         "статус": "Доставка: етап доставки; Платежі: ініційовано/підтверджено/повернено"}
OTHER = {"товар": "лише Доставка (у Платежів «—»)", "адреса": "лише Доставка", "ціна": "лише Платежі", "сума": "лише Платежі"}


def key(term):
    t = term.lower().replace("'", "ʼ")
    return next((k for k in [*TABLE, *OTHER] if t.startswith(k[:5])), t)


norm = lambda s: " ".join(s.lower().replace("«", "").replace("»", "").split()).strip(" .")
for seed in (1, 2, 3):
    rec = ask(HERE, f"homonyms_s{seed}", PROMPT, seed=seed)
    items = json.loads(code_block(rec["content"]))
    found = [key(i["термін"]) for i in items]
    print(f"== прогін {seed}: термінів {len(items)}")
    print(f"   з конфліктів табл. 5.23 для цих двох служб: {len(set(found) & set(TABLE))} з {len(TABLE)}; "
          f"пропущено: {', '.join(sorted(set(TABLE) - set(found))) or 'немає'}")
    fake = 0
    for i in items:
        a = norm(i.get("цитата_логістики", ""))
        b = norm(i.get("цитата_фінансів", ""))
        ok_a, ok_b = bool(a) and a in norm(logistics), bool(b) and b in norm(finance)
        fake += not (ok_a and ok_b)
        k = key(i["термін"])
        tag = "табл. 5.23" if k in TABLE else "інший рядок табл. 5.23" if k in OTHER else "поза таблицею"
        print(f"   [{tag}] {i['термін']}: цитати дослівні — логістика {'так' if ok_a else 'НІ'}, фінанси "
              f"{'так' if ok_b else 'НІ'}")
        print(f"        логістика: {i.get('логістика', '')[:110]}")
        print(f"        фінанси:   {i.get('фінанси', '')[:110]}")
    print(f"   записів з недослівною цитатою: {fake}")

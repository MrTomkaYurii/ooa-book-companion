"""Завдання 6.4-5. Цикл виправлення (лістинг 6.22) для чернеток автомата, згенерованих за лістингом 6.18.

  python solutions/ch06/6.4/llm_repair.py   (після solutions/ch06/6.3/llm_hsm.py; відповіді в runs/)

Чернетки — три прогони шаблону з 6.3-5. Не більше трьох ітерацій; зупинка, коли hsm.py check і diff
не дають зауважень.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.path.insert(0, str(HERE.parents[1] / "ch06/6.3"))
sys.stdout.reconfigure(encoding="utf-8")
import llm_hsm as h  # noqa: E402
from llm import ask  # noqa: E402

REFERENCE = (f"[КОНТРАКТИ]\n{h.contract_summary()}\n[МОДЕЛЬ]\n{h.MODEL_PART}\n[АВТОМАТ-ЕТАЛОН, плоский v5]\n{h.FLAT}")


def prompt(model_text, feedback):
    return f"""Роль: ти — аналітик, що виправляє модель аналізу UML 2.5.1 за зауваженнями
      засобів перевірки. Семантика виконання — PSSM / fUML.
Вхід:
  [МОДЕЛЬ]
{model_text}
  [ЗАУВАЖЕННЯ]
{feedback}
  [ЕТАЛОНИ] (лише для читання)
{REFERENCE}
Правила:
  1. Виправляй лише елементи, на які вказують зауваження. Не змінюй нічого іншого.
  2. Виправляй спершу зауваження структури (СА1–СА4), потім виконання (Д1),
     потім узгодженості (СА8).
  3. Не вилучай елемент лише для того, щоб зникло зауваження. Якщо елемент
     потрібен вимогам, поясни, чому зауваження хибне.
  4. Не змінюй чисел, тривалостей, умов і дій без посилання на вимогу (СВ-NN).
  5. Якщо зауваження вимагає рішення, якого немає у вхідних даних,
     познач його «ВІДКРИТЕ» і не вигадуй відповіді.
Вихід:
  - виправлена модель повністю одним блоком ```plantuml;
  - таблиця: зауваження → зміна → обґрунтування."""


def clean(result):
    return result["parsed"] and not (result["errors"] or result["warnings"]) and result["divergences"] == 0


def main():
    (HERE / "runs").mkdir(exist_ok=True)
    for seed in (1, 2, 3):
        path = h.HERE / "runs" / f"hsm_шаблон_s{seed}.puml"
        text, result = path.read_text(encoding="utf-8"), h.evaluate(path)
        print(f"== чернетка {seed}: ітерація 0: {h.describe(result)}")
        for iteration in (1, 2, 3):
            if clean(result):
                break
            record = ask(HERE, f"repair_s{seed}_i{iteration}", prompt(text, result["feedback"]), seed=seed,
                         num_predict=5000)
            new = h.puml(record["content"])
            target = HERE / "runs" / f"repair_s{seed}_i{iteration}.puml"
            target.write_text(new, encoding="utf-8", newline="\n")
            removed = len([x for x in text.splitlines() if "-->" in x]) - len([x for x in new.splitlines() if "-->" in x])
            same = new.strip() == text.strip()
            text, result = new, h.evaluate(target)
            print(f"   ітерація {iteration} ({record['eval_count']} токенів, {record['done_reason']}): "
                  f"{h.describe(result)}; переходів {'менше на ' + str(removed) if removed > 0 else 'не менше'}"
                  + ("; МОДЕЛЬ НЕ ЗМІНИЛАСЯ" if same else ""))


if __name__ == "__main__":
    main()

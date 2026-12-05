"""Завдання 6.3-5. Ієрархічний автомат від LLM: простий запит і шаблон лістингу 6.18.

  python solutions/ch06/6.3/llm_hsm.py      (відповіді кешуються в runs/)

У шаблоні [ПРИКЛАД] — вигаданий фрагмент про іншу сутність (зміна курʼєра), а не фрагмент v6, щоб
не підказувати відповідь. [КОНТРАКТИ] згенеровано з contracts_v2.ct.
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

V5 = ROOT / "chapters/ch05/code/p54-uk/order_states_v5.puml"
P62, P63 = ROOT / "chapters/ch06/code/p62-uk", ROOT / "chapters/ch06/code/p63-uk"
FLAT = V5.read_text(encoding="utf-8")
CONTRACTS_FILE = P62 / "contracts_v2.ct"
SCENARIOS = sorted(P63.glob("ш*.json"))


def contract_summary():
    out = []
    for block in re.findall(r"(?ms)^операція .*?^кінець", CONTRACTS_FILE.read_text(encoding="utf-8")):
        name = re.match(r"операція\s+([^\s(]+)", block).group(1)
        event = re.search(r"(?m)^\s*подія:\s*(.+)$", block)
        if not event:
            continue
        pre = [m for m in re.findall(r"(?m)^\s*pre \S+ (.+)$", block) if "статус" in m]
        new = re.findall(r"встановити замовлення\.статус := СтатусЗамовлення::(\S+)", block)
        new += re.findall(r"встановити з\.статус := СтатусЗамовлення::(\S+)", block)
        out.append(f"{name}: подія «{event.group(1).strip()}»; передумова на статус: "
                   f"{'; '.join(pre) or 'немає'}; новий статус: {', '.join(new) or 'без зміни'}")
    return "\n".join(out)


MODEL_PART = """перелік СтатусЗамовлення: створено, оплачено, готується, готово, переданоКурʼєру, доставлено, скасовано
атрибути Замовлення, доступні умовам: спосібОплати : {картка, готівка, гаманець}"""
EXAMPLE = """state ЗмінаКурʼєра {
  [*] --> вільний
  вільний --> зайнятий : взятиЗамовлення
  зайнятий --> вільний : завершитиЗамовлення
}
ЗмінаКурʼєра --> поза_зміною : завершитиЗміну"""
SIMPLE = ("Перебудуй цей плоский автомат станів на ієрархічний. Відповідь — PlantUML в одному блоці ```.\n\n"
          + FLAT)
TEMPLATE = f"""Роль: ти — аналітик, що уточнює автомат життєвого циклу класу UML 2.5.1
      (семантика виконання — PSSM: внутрішній перехід має пріоритет, RTC).
Вхід:
  [АВТОМАТ]
{FLAT}
  [КОНТРАКТИ]
{contract_summary()}
  [МОДЕЛЬ]
{MODEL_PART}
  [ПРИКЛАД]
{EXAMPLE}
Крок 1. Побудуй матрицю «стан × подія» для [АВТОМАТ]: перехід / відкладено / відкинуто.
Крок 2. Знайди групи станів зі спільними переходами і незалежні аспекти поведінки.
        Для кожного запропонуй складений стан або регіон і поясни, чому.
Крок 3. Побудуй ієрархічний автомат у PlantUML:
  - кожен регіон має [*];
  - стани переліку статусів — лише в одному регіоні;
  - синхронізація регіонів — умовою oclIsInState(…), не doActivity;
  - не вводь do/… для дій акторів;
  - збережи всі умови [АВТОМАТ], якщо не пояснюєш їх зміну.
Крок 4. Для кожного контракту з [КОНТРАКТИ] покажи перехід, що обробляє подію в кожному
        дозволеному стані.
Крок 5. Перелічи сценарії, у яких поведінка нового автомата відрізняється від [АВТОМАТ],
        і для кожного — чи це навмисно. Невизначене познач «ВІДКРИТЕ».
Готовий автомат із кроку 3 подай одним блоком ```plantuml (від @startuml до @enduml)."""


def puml(text):
    found = [b for b in re.findall(r"```[A-Za-z]*[ \t]*\r?\n(.*?)```", text, re.S) if "-->" in b]
    if found:
        return max(found, key=len).strip() + "\n"
    m = re.search(r"@startuml.*?(@enduml|\Z)", text, re.S)
    return m.group(0).strip() + "\n" if m else code_block(text)


def normalise(text):
    """Приймає два записи, дозволені PlantUML, але не підмножиною hsm.py, не змінюючи змісту:
    обгортку «package … { }» і рядок «state "Мітка" as імʼя : дія; дія»."""
    lines, wrappers, depth = [], [], 0
    for line in text.splitlines():
        s = line.strip()
        if re.match(r"package\b.*\{$", s):
            wrappers.append(depth)
            depth += 1
            continue
        if s.endswith("{"):
            depth += 1
        elif s == "}":
            depth -= 1
            if wrappers and wrappers[-1] == depth:
                wrappers.pop()
                continue
        m = re.match(r'state\s+"[^"]*"\s+as\s+([^\s:{]+)\s*(?::\s*(.*))?$', s)
        if m:
            name, rest = m.group(1), (m.group(2) or "").strip()
            actions = re.split(r"[;,]\s*(?=(?:entry|exit|do|defer)\s*/)", rest) if rest else []
            lines += [f"state {name} : {a.strip()}" for a in actions] or [f"state {name}"]
            continue
        lines.append(line)
    return "\n".join(lines) + "\n"


def hsm(*args):
    r = subprocess.run([sys.executable, str(ROOT / "tools/hsm_uk.py"), *map(str, args)], capture_output=True,
                       encoding="utf-8", timeout=300)
    return r.returncode, r.stdout, r.stderr


def evaluate(path):
    """Повертає словник: parsed, errors, warnings, divergences (або None), feedback (текст для виправлення)."""
    common = ["--model", P62 / "domain_v5.puml"]
    _, out, err = hsm("check", path, "--contracts", CONTRACTS_FILE, *common)
    total = re.search(r"Підсумок: помилок (\d+), попереджень (\d+)", out)
    if not total:
        last = (err or out).strip().splitlines()[-1][:300]
        return {"parsed": False, "message": last, "feedback": "hsm.py check не зміг прочитати модель: " + last}
    notes = out.split("Зауваження:")[-1].strip() if "Зауваження:" in out else ""
    _, diff, err2 = hsm("diff", V5, path, *SCENARIOS, *common)
    summary = re.search(r"Підсумок: сценаріїв (\d+), розбіжностей (\d+)", diff)
    bad = []
    lines = diff.splitlines()
    for i, line in enumerate(lines):
        if "РОЗБІЖНІСТЬ" in line and ".json" in line:
            bad.append(line.strip() + " | " + (lines[i + 1].strip() if i + 1 < len(lines) else ""))
    feedback = ("hsm.py check:\n" + (notes or "зауважень немає") + "\n\nhsm.py diff щодо плоского автомата v5:\n"
                + ("\n".join(bad) if summary else "виконання не вдалося: " + (err2.strip().splitlines() or ["?"])[-1]))
    return {"parsed": True, "errors": int(total.group(1)), "warnings": int(total.group(2)),
            "divergences": int(summary.group(2)) if summary else None, "notes": notes, "bad": bad,
            "feedback": feedback}


def describe(result):
    if not result["parsed"]:
        return "не прочитано: " + result["message"]
    diverge = "виконання не вдалося" if result["divergences"] is None else f"розбіжностей з v5 {result['divergences']} з 9"
    return f"помилок {result['errors']}, попереджень {result['warnings']}; {diverge}"


def main():
    (HERE / "runs").mkdir(exist_ok=True)
    for style, prompt in (("простий", SIMPLE), ("шаблон", TEMPLATE)):
        for seed in (1, 2, 3):
            record = ask(HERE, f"hsm_{style}_s{seed}", prompt, seed=seed, num_predict=6000)
            path = HERE / "runs" / f"hsm_{style}_s{seed}.puml"
            path.write_text(puml(record["content"]), encoding="utf-8", newline="\n")
            result = evaluate(path)
            print(f"== {style}, прогін {seed} ({record['eval_count']} токенів, {record['done_reason']}): {describe(result)}")
            if result["parsed"]:
                for line in result["notes"].splitlines()[:12]:
                    print("      " + line.strip()[:180])
                for line in result["bad"]:
                    print("      " + line[:180])
            machine_text = path.read_text(encoding="utf-8")
            composite = len(re.findall(r"(?m)^\s*state .*\{\s*$", machine_text))
            separators = len(re.findall(r"(?m)^\s*(?:--|\|\|)\s*$", machine_text))
            print(f"      складених станів {composite}, роздільників регіонів {separators}, "
                  f"умов oclIsInState {machine_text.count('oclIsInState')}")
            fixed = normalise(machine_text)
            if fixed != machine_text:
                target = path.with_suffix(".norm.puml")
                target.write_text(fixed, encoding="utf-8", newline="\n")
                again = evaluate(target)
                print(f"      після нормалізації запису (без «package», дії в окремих рядках): {describe(again)}")
                if again["parsed"]:
                    for line in again["notes"].splitlines()[:8]:
                        print("         " + line.strip()[:170])


if __name__ == "__main__":
    main()

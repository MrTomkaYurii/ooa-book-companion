"""Завдання 6.2-5. SSD і контракти UC5 від LLM: простий запит і запит за шаблоном лістингу 6.12.

  python solutions/ch06/6.2/llm_ssd.py      (відповіді кешуються в runs/; без Ollama лише оцінювання)

Перевірка tools/ssd_check.py:
  А — SSD моделі з ЕТАЛОННИМИ контрактами (порівнювано для обох запитів);
  Б — лише для шаблону: контракти UC5 моделі замість еталонних, сценарії с5 і с6 виконуються.
Рахуються зауваження, яких немає в еталона. Простий запит контрактів не просить.
"""
import collections
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from llm import ask  # noqa: E402

P54, P62 = ROOT / "chapters/ch05/code/p54-uk", ROOT / "chapters/ch06/code/p62-uk"
SPECS = (P54 / "uc_specs_v3.md").read_text(encoding="utf-8")
UC5 = re.search(r"(?ms)^# UC5 .*?(?=^# UC\d|\Z)", SPECS).group(0).strip()
DOMAIN = (P62 / "domain_v5.puml").read_text(encoding="utf-8")
SM = (P54 / "order_states_v5.puml").read_text(encoding="utf-8")
CONTRACTS = (P62 / "contracts_v2.ct").read_text(encoding="utf-8")
OPS = ("скасуватиЗамовлення", "скасуватиОператором")

SIMPLE = f"Побудуй діаграму послідовності для прецедента. Відповідь — PlantUML в одному блоці ```.\n\n{UC5}"
TEMPLATE = f"""Роль: ти — аналітик, що будує модель аналізу (не проєкту) за UML 2.5.1.
Вхід:
  [СПЕЦИФІКАЦІЯ]
{UC5}
  [МОДЕЛЬ]
{DOMAIN}
  [АВТОМАТ]
{SM}
Завдання 1. Побудуй SSD у PlantUML:
  - учасники: лише актори зі специфікації та одна лінія «:Платформа доставки» <<система>>;
  - жодних контролерів, сервісів, баз даних;
  - імена операцій — намір актора (дієслово + поняття моделі), параметри — поняття моделі;
  - кожне розширення — фрагмент alt/opt/loop/break з умовою, що починається
    з ідентифікатора розширення (напр. «4а: …»), або коментар «' поза SSD: <id> — <причина>»;
  - зовнішні системи — асинхронні повідомлення (->>), подія часу — знайдене повідомлення ([->>).
Завдання 2. Для кожної операції, що змінює стан, напиши контракт у форматі:
  операція <імʼя>(<параметр> : <тип>, …)
    подія: <подія автомата або порожньо>
    pre <імʼя>: <вираз OCL>
    ефект: створити | встановити | звʼязати | розірвати | якщо | для
    post <імʼя>: <вираз OCL — властивість результату, не копія ефекту>
  Використовуй лише класи, атрибути, ролі й літерали з [МОДЕЛЬ];
  встанови всі обовʼязкові атрибути й звʼязки нових обʼєктів;
  зміни статусу — лише переходами з [АВТОМАТ].
Завдання 3. Перелічи питання, на які специфікація не дає відповіді
  (не вигадуй відповідей, познач їх «ВІДКРИТЕ»).

Технічні вимоги до оформлення (щоб відповідь прочитав інструмент):
  - перший блок ``` — SSD; на початку діаграми рядок «' прецедент: UC5»; лінію системи оголоси так:
    participant ":Платформа доставки" as С <<система>>
  - другий блок ``` — контракти; кожен завершується рядком «кінець»; рядки ефекту йдуть з відступом під «ефект:»,
    по одній дії в рядку, наприклад «встановити замовлення.статус := СтатусЗамовлення::скасовано»,
    «створити п : Платіж», «звʼязати замовлення.платежі += п», «розірвати д.курʼєр», «нехай д := замовлення.доставка»."""


def blocks(text):
    return [b.strip() + "\n" for b in re.findall(r"```[A-Za-z]*[ \t]*\r?\n(.*?)```", text, re.S)]


def check(folder, ssd, contracts, scenarios):
    args = [sys.executable, "-I", ROOT / "tools/ssd_check_uk.py", "--model", folder / "domain_v5.puml",
            "--sm", P54 / "order_states_v5.puml", "--ocl", folder / "delivery_v3.ocl",
            "--uc", ROOT / "chapters/ch04/code/p43-uk/uc_v3_client.puml",
            ROOT / "chapters/ch04/code/p43-uk/uc_v3_seller_courier.puml", "--specs", P54 / "uc_specs_v3.md",
            "--contracts", contracts, "--ssd", *ssd, "--json", folder / "report.json"]
    if scenarios:
        args += ["--scenario", *scenarios]
    (folder / "report.json").unlink(missing_ok=True)
    r = subprocess.run([str(a) for a in args], capture_output=True, encoding="utf-8")
    if not (folder / "report.json").exists():
        return None, (r.stderr or r.stdout).strip().splitlines()[-1]
    found = json.loads((folder / "report.json").read_text(encoding="utf-8"))["зауваження"]
    return {(f["правило"], f["файл"], f["опис"]) for f in found}, ""


def report(label, found, base, note=""):
    if found is None:
        print(f"   {label}: інструмент не прочитав модель — {note[:200]}")
        return
    new = found - base
    # сценарії очікують відмову за НАЗВОЮ еталонної передумови; інша назва в моделі — не вада моделі
    renamed = {x for x in new if x[0] == "КО7" and "очікувалася відмова за" in x[2]}
    new -= renamed
    if renamed:
        label += f" [не враховано розбіжностей лише в назві передумови: {len(renamed)}]"
    counts = collections.Counter(r for r, _, _ in new)
    print(f"   {label}: нових зауважень {len(new)}: "
          + (", ".join(f"{r} — {n}" for r, n in sorted(counts.items())) or "немає"))
    for rule, file, text in sorted(new)[:14]:
        print(f"      [{rule}] {file}: {text[:170]}")


def normalise(contracts):
    """ssd_check.py чутливий до відступів: вирівнюємо їх, не змінюючи тексту; порожнє «подія:» вилучаємо."""
    out, base = [], None
    for line in contracts.splitlines():
        text = line.strip()
        if not text or text == "подія:":
            continue
        if text.startswith("операція ") or text == "кінець":
            out.append(text)
            base = None
        elif re.match(r"(?:(?:подія|прецедент|актор|вимоги|зміни):|(?:pre|post)\s|ефект:)", text):
            out.append("  " + text)
            base = None
        else:                                            # дія ефекту: зберігаємо відносну вкладеність
            indent = len(line) - len(line.lstrip())
            base = indent if base is None else min(base, indent)
            out.append("    " + " " * (indent - base) + text)
    return "\n".join(out) + "\n"


def merged(llm_contracts):
    """Еталонні контракти, у яких контракти операцій UC5 замінено контрактами моделі."""
    text = CONTRACTS
    for op in OPS:
        start = text.index(f"операція {op}(")
        end = text.index("\nкінець", start) + len("\nкінець")
        text = text[:start] + text[end:]
    own = re.sub(r"(?m)^\s*ролі:.*?^\s*кінець\s*$", "", llm_contracts, flags=re.S)
    return text.rstrip() + "\n\n" + normalise(own)


def main():
    tmp = Path(tempfile.mkdtemp(prefix="ssd_llm_"))
    folder = tmp / "m"
    shutil.copytree(P62, folder)
    others = [folder / f"ssd_uc{x}.puml" for x in ("1", "2", "3_6", "7_8", "4")]
    scenarios = [folder / "с5_скасування.json", folder / "с6_оператор.json"]
    reference = folder / "ssd_uc5.puml"
    base_static, _ = check(folder, [reference], folder / "contracts_v2.ct", [])
    base_run, _ = check(folder, [*others, reference], folder / "contracts_v2.ct", scenarios)
    for style, prompt in (("простий", SIMPLE), ("шаблон", TEMPLATE)):
        for seed in (1, 2, 3):
            record = ask(HERE, f"ssd_{style}_s{seed}", prompt, seed=seed, num_predict=4000)
            found = blocks(record["content"])
            print(f"== {style}, прогін {seed}: {record['eval_count']} токенів, {record['done_reason']}, блоків {len(found)}")
            ssd_text = next((b for b in found if "@startuml" in b or "->" in b), None)
            if not ssd_text:
                print("   SSD не знайдено")
                continue
            ssd = folder / "ssd_uc5.puml"
            original = (P62 / "ssd_uc5.puml").read_text(encoding="utf-8")
            ssd.write_text(ssd_text, encoding="utf-8")
            (HERE / "runs" / f"ssd_{style}_s{seed}.puml").write_text(ssd_text, encoding="utf-8", newline="\n")
            result, note = check(folder, [ssd], folder / "contracts_v2.ct", [])
            report("А (SSD з еталонними контрактами)", result, base_static, note)
            contracts_text = next((b for b in found if "операція " in b), None) if style == "шаблон" else None
            if contracts_text:
                (HERE / "runs" / f"ssd_{style}_s{seed}.ct").write_text(contracts_text, encoding="utf-8", newline="\n")
                combined = folder / "contracts_llm.ct"
                combined.write_text(merged(contracts_text), encoding="utf-8")
                result, note = check(folder, [*others, ssd], combined, scenarios)
                report("Б (SSD і контракти моделі, сценарії с5, с6)", result, base_run, note)
                print("   операції в контрактах моделі: "
                      + ", ".join(re.findall(r"(?m)^\s*операція\s+([^\s(]+)", contracts_text)))
            elif style == "шаблон":
                print("   контрактів у відповіді не знайдено")
            ssd.write_text(original, encoding="utf-8")
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()

"""FOR UKRAINIAN TEXT: recorded experiment on the Ukrainian model, prompts and answers.

Завдання 9.1-1. Конвеєр рис. 9.1 для вимоги СВ-Л1 («бонусні бали»), по одному прогону на етап (t=0, зерно 1).

Кожен наступний етап отримує артефакт, ПРИЙНЯТИЙ аналітиком (файли task1/accepted_*), а не сиру відповідь.
  python task1.py <етап>      етап: glossary | model | ocl | contract | duties | code
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "solutions/common"))
sys.path.insert(0, str(ROOT / "chapters/ch09/code/p91-uk"))
import llm  # noqa: E402
import pipeline_demo as P  # noqa: E402

HERE = Path(__file__).resolve().parent / "task1"
REQ = (HERE / "reference.md").read_text(encoding="utf-8").split("**Вимога СВ-Л1.** ")[1].split("\n\n")[0]


def acc(name):
    return (HERE / f"accepted_{name}").read_text(encoding="utf-8")


def prompt(stage):
    model = f"Модель предметної області (PlantUML):\n```plantuml\n{P.MODEL_CORE}```\n"
    if stage == "glossary":
        return (f"{model}Нова вимога:\n{REQ}\n\nЗавдання: склади глосарій НОВИХ понять вимоги: таблиця "
                "«термін | визначення | синоніми». Не додавай понять, яких немає у вимозі.")
    if stage == "model":
        return (f"{model}Нова вимога:\n{REQ}\nПрийнятий глосарій:\n{acc('glossary.md')}\n\nЗавдання: запиши ЛИШЕ ЗМІНИ "
                "моделі (нові атрибути, класи, асоціації) у тій самій нотації одним блоком ```plantuml```.")
    full = (f"Модель предметної області (PlantUML):\n```plantuml\n{P.MODEL_CORE}```\n"
            f"Прийняті зміни моделі:\n```plantuml\n{acc('model.puml') if stage != 'glossary' else ''}```\n"
            "Сума замовлення — self.сумаЗначення (Integer, грн).\n")
    if stage == "ocl":
        return (f"{full}Нова вимога:\n{REQ}\n\nЗавдання: запиши інваріанти OCL, що випливають з вимоги, одним блоком "
                "```ocl``` у форматі\ncontext <Клас>\ninv <Імʼя>: <вираз>")
    if stage == "contract":
        return (f"{full}Прийняті інваріанти:\n```ocl\n{acc('inv.ocl')}```\nЧинний контракт (мова контрактів):\n```\n{P.OP}```\n"
                f"Нова вимога:\n{REQ}\n\nЗавдання: перепиши контракт оформитиЗамовлення з урахуванням вимоги (новий "
                "параметр, передумови, ефект). Повний контракт одним блоком ```.")
    if stage == "duties":
        return (f"{full}Прийнятий контракт:\n```\n{acc('contract.ct')}```\nНова вимога:\n{REQ}\n\n"
                "Розподіли за GRASP нові обовʼязки: (1) перевірка ліміту списання; (2) зменшення балансу під час "
                "оформлення; (3) нарахування балів після доставки; (4) повернення балів при скасуванні. Формат: "
                "для кожного — рядок «Відправник -> Отримувач : повідомлення(аргументи)». Контролери прецедентів: "
                "КонтролерОформлення, КонтролерДоставки, КонтролерСкасування.")
    if stage == "code":
        return (f"Прийняті правила (інваріанти й контракт):\n```ocl\n{acc('inv.ocl')}```\n```\n{acc('contract.ct')}```\n"
                f"Вимога:\n{REQ}\n\nНапиши на Python (лише стандартна бібліотека, суми — цілі гривні) функції:\n"
                "accrued(сума) -> бали за доставлене замовлення\n"
                "max_redeem(баланс, сума) -> найбільша кількість балів, яку можна списати\n"
                "redeem(баланс, сума, бали) -> (новий_баланс, до_сплати); порушення правил — ValueError\n"
                "cancel(баланс, списані) -> новий баланс після скасування\nОдин блок ```python```.")
    raise SystemExit("невідомий етап")


sys.stdout.reconfigure(encoding="utf-8")
stage = sys.argv[1]
r = llm.ask(HERE, stage, prompt(stage), seed=1, temperature=0.0, num_predict=2500, num_ctx=12000, system=P.SYS)
(HERE / f"raw_{stage}.md").write_text(r["content"] + "\n", encoding="utf-8", newline="\n")
print(r["content"])

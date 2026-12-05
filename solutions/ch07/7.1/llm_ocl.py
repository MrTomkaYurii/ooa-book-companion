"""Завдання 7.1-6. Інваріанти OCL від LLM для трьох бізнес-правил.

  python solutions/ch07/7.1/llm_ocl.py   (відповіді в runs/)

Два оракули:
  1. перевірка типів Eclipse OCL (книжковий OclTypeCheck.java, типізована модель);
  2. змістова звірка: інваріант моделі обчислюється на знімках простору v6 (model_validate.py) і
     порівнюється з еталонним інваріантом книги (В7, Кр1, Г1). Для Кр1 додано знімок, у якому друга
     доставка курʼєра вже завершена.
"""
import itertools
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "solutions/common"))
sys.path.insert(0, str(ROOT / "chapters/ch07/code/p73-uk"))
sys.stdout.reconfigure(encoding="utf-8")
from javarun import run  # noqa: E402
from llm import ask  # noqa: E402
from ocl_fix import fix  # noqa: E402
import model_validate as mv  # noqa: E402
from ssd_check_uk import World, load_ocl  # noqa: E402
from ocl_mini_uk import Evaluator, OclError  # noqa: E402

P71 = ROOT / "chapters/ch07/code/p71-uk"
MODEL_TEXT = (ROOT / "chapters/ch07/code/p72-uk/domain_v6.puml").read_text(encoding="utf-8")
RULES = [
    ("Р1", "Усі ціни позицій замовлення й усі його платежі виражені у валюті мінімальної суми продавця.",
     "В7_однаВалюта"),
    ("Р2", "Курʼєр не може мати більше однієї незавершеної доставки (доставка незавершена, доки не зафіксовано "
     "фактичний час).", "Кр1_неБільшеОднієїАктивної"),
    ("Р3", "Якщо замовлення оплачують готівкою, то доки воно не доставлене, платежів у нього немає.",
     "Г1_готівкаБезПлатежуДоВручення"),
]
PROMPT = f"""Нижче модель предметної області (PlantUML). Запиши інваріанти OCL 2.4 для трьох бізнес-правил.
Ролі асоціацій мають імена класів з малої літери: клієнт, замовлення, продавець, позиції, товар, товари,
платежі, доставка, доставки, курʼєр. Літерали переліків пиши з кваліфікацією, наприклад
СтатусЗамовлення::створено. Кожен інваріант — окремим блоком:
context <Клас>
inv Р<номер>: <вираз>
Відповідь — лише три інваріанти в одному блоці ```.

{MODEL_TEXT}
Правила:
""" + "\n".join(f"{code}. {text}" for code, text, _ in RULES)


def parse(answer):
    body = "\n".join(re.findall(r"```[A-Za-z]*[ \t]*\r?\n(.*?)```", answer, re.S)) or answer
    body = re.sub(r"--[^\n]*", "", re.sub(r"(?m)^\s*(end)?package.*$", "", body))
    out = {}
    for block in re.split(r"(?m)^\s*context\s+", body)[1:]:
        head = re.match(r"(\S+)", block).group(1)
        for part in re.split(r"(?=\binv\s)", block)[1:]:
            m = re.match(r"inv\s+(Р\d)[^:]*:(.*)", part, re.S)
            if m:
                out[m.group(1)] = (head.split("::")[0], " ".join(m.group(2).split()))
    return out


def snapshots():
    out = []
    for combo in itertools.product(*mv.DIMS.values()):
        p = dict(zip(mv.DIMS, combo))
        out.append(mv.order_snapshot(p["статус"], p["спосіб"], p["курʼєр"], p["фактичнийЧас"], p["платежі"],
                                     p["плановийЧас"]))
    for pert in mv.PERTURB.values():
        base, f = pert if isinstance(pert, tuple) else (mv.BASE, pert)
        out.append(mv.order_snapshot(*base.values(), extra=f))

    def finished(o, links):
        mv.busy_courier(o, links)
        o["дос9"]["фактичнийЧас"] = mv.t("12:20")
        o["з9"]["статус"] = "доставлено"

    out.append(mv.order_snapshot(*mv.BASE.values(), extra=finished))
    return out


def two_orders():
    """Два НЕЗАЛЕЖНІ допустимі замовлення: перше — базове з простору, друге — оплачене онлайн в іншого
    продавця. У другому варіанті цей продавець працює в EUR (ціни й платіж другого замовлення — в EUR)."""
    out = []
    for currency in ("UAH", "EUR"):
        def add(o, links, currency=currency):
            o["пр2"]["мінімальнаСума"] = mv.money(300, currency)
            o["т3"]["ціна"] = mv.money(420, currency)
            o["з2"] = {"клас": "Замовлення", "код": {"значення": "7300"}, "номер": "З-0002",
                       "часСтворення": mv.t("12:05"), "спосібОплати": "картка", "статус": "оплачено"}
            o["пз3"] = {"клас": "ПозиціяЗамовлення", "кількість": 1, "ціна": mv.money(420, currency)}
            o["дос2"] = {"клас": "Доставка", "адреса": {"місто": "Київ", "вулиця": "Хрещатик", "будинок": "1"},
                         "плановийЧас": mv.t("12:50")}
            o["пл9"] = {"клас": "Платіж", "вид": "оплата", "сума": mv.money(420, currency), "час": mv.t("12:10")}
            links += [["з2", "клієнт", "к1"], ["з2", "продавець", "пр2"], ["з2", "позиції", "пз3"],
                      ["пз3", "товар", "т3"], ["з2", "доставка", "дос2"], ["з2", "платежі", "пл9"]]
        out.append(mv.order_snapshot(*mv.BASE.values(), extra=add))
    return out


def holds(model, snapshot, name):
    """True — інваріант виконано для всіх обʼєктів, False — порушено, None — не обчислюється."""
    world = World(model, snapshot, mv.CLOCK0, 5)
    cls, _, ast, _ = next(i for i in model.invs if i[1] == name)
    ok = True
    for ref in world.all_instances(cls):
        try:
            ok = bool(Evaluator(world).ev(ast, {"self": ref})) and ok
        except (OclError, TypeError, KeyError, AttributeError):
            return None
    return ok


def evaluate(book, cases, truth, found, tag):
    pairs = two_orders()
    jobs = "\n====\n".join(f"# {code}\ncontext {cls}\ninv {code}: {expr}" for code, (cls, expr) in sorted(found.items()))
    job_file = HERE / "runs" / f"{tag}.jobs.txt"
    job_file.write_text(jobs + "\n", encoding="utf-8", newline="\n")
    status, out, err = run([P71 / "OclTypeCheck.java"], [P71 / "domain_v5_typed.ecore", job_file])
    verdicts = re.findall(r"(?m)^(ТАК|ПОМ)\s+(Р\d)[^\n]*(?:\n      ([^\n]*))?", out)
    types = {code: (v, message) for v, code, message in verdicts}
    for code, text, ref in RULES:
        if code not in found:
            print(f"   {code}: інваріанта немає")
            continue
        cls, expr = found[code]
        print(f"   {code} [context {cls}] {expr[:230]}")
        verdict, message = types.get(code, ("?", (err or out)[-200:]))
        print(f"      типи (Eclipse OCL): {'без помилок' if verdict == 'ТАК' else 'ПОМИЛКА ' + message[:200]}")
        ocl = Path(tempfile.mkdtemp()) / "llm.ocl"
        ocl.write_text(f"package доставка\ncontext {cls}\ninv {code}: {expr}\nendpackage\n", encoding="utf-8")
        model, _, _ = mv.load()
        try:
            load_ocl(ocl, model)
        except Exception as ex:
            print(f"      зміст: ocl_mini не розібрав вираз ({str(ex)[:120]})")
            continue
        values = [holds(model, s, code) for s in cases]
        undefined = sum(v is None for v in values)
        missed = sum(t is False and v is True for t, v in zip(truth[code], values))
        false_alarm = sum(t is True and v is False for t, v in zip(truth[code], values))
        equal = undefined == 0 and missed == 0 and false_alarm == 0
        print(f"      зміст на {len(cases)} знімках: пропущено порушень {missed}, хибних порушень {false_alarm}, "
              f"не обчислено {undefined} → {'збігається з ' + ref if equal else 'РОЗХОДИТЬСЯ з ' + ref} "
              f"(порушень за еталоном {sum(t is False for t in truth[code])})")
        assert all(holds(book, s, ref) for s in pairs), "знімки двох замовлень мають бути допустимими"
        wrong = sum(holds(model, s, code) is not True for s in pairs)
        print(f"      два незалежні замовлення ({len(pairs)} допустимі знімки): хибних порушень {wrong}"
              + ("  ← простір знімків цього не бачив" if wrong and equal else ""))


def main():
    book, _, _ = mv.load()
    cases = snapshots()
    truth = {code: [holds(book, s, ref) for s in cases] for code, _, ref in RULES}
    (HERE / "runs").mkdir(exist_ok=True)
    for seed in (1, 2, 3):
        record = ask(HERE, f"ocl_s{seed}", PROMPT, seed=seed, num_predict=2000)
        found = parse(record["content"])
        print(f"== прогін {seed} ({record['eval_count']} токенів, {record['done_reason']}): інваріантів {len(found)}")
        evaluate(book, cases, truth, found, f"ocl_s{seed}")
        fixed = {code: (cls, fix(expr)) for code, (cls, expr) in found.items()}
        if fixed != found:
            print("   -- після виправлення лише синтаксису")
            evaluate(book, cases, truth, fixed, f"ocl_s{seed}.fixed")


if __name__ == "__main__":
    main()

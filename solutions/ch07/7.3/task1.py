"""Завдання 7.3-1. Операція частковеПовернення і повторна валідація моделі.

  python solutions/ch07/7.3/task1.py

Функції space і explore беруться з chapters/ch07/code/p73-uk/model_validate.py без змін; доповнено лише
дані (шаблони платежів, кандидати викликів) і файли моделі. Три кроки:
  v7   — модель книги (відтворення);
  v8a  — додано операцію й послаблено П3, решту не змінено;
  v8   — скасуватиОператором повертає не всю суму, а залишок.
"""
import ast
import contextlib
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P73 = ROOT / "chapters/ch07/code/p73-uk"
sys.path.insert(0, str(P73))
import model_validate as mv  # noqa: E402
from ocl_mini_uk import Ref  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
BOOK_FILE = mv.__file__


def sub(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def write(path, text):
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


P3_OLD = "    self.платежі->exists(п | п.вид = ВидПлатежу::повернення) implies self.статус = СтатусЗамовлення::скасовано\n"
P3_NEW = ("    self.платежі->exists(п | п.вид = ВидПлатежу::повернення)\n"
          "      implies (self.статус <> СтатусЗамовлення::створено and self.статус <> СтатусЗамовлення::оплачено)\n")
OPERATION = """
операція частковеПовернення(замовлення : Замовлення, сума : Real)
  прецедент: UC12 (часткове повернення)
  актор: Оператор підтримки
  зміни: Платіж
  pre П1_готується: замовлення.статус = СтатусЗамовлення::готується
  pre П2_сумаДодатна: сума > 0
  pre П3_меншеЗалишку: сума < замовлення.платежі->select(п | п.вид = ВидПлатежу::оплата)->collect(п | п.сума.сума)->sum() - замовлення.платежі->select(п | п.вид = ВидПлатежу::повернення)->collect(п | п.сума.сума)->sum()
  ефект:
    створити п : Платіж
    встановити п.вид := ВидПлатежу::повернення
    встановити п.сума := гроші(сума, замовлення.продавець.мінімальнаСума.валюта)
    встановити п.час := тепер()
    звʼязати замовлення.платежі += п
  post Q1_сальдоЗменшене: замовлення.платежі->select(п | п.вид = ВидПлатежу::повернення)->collect(п | п.сума.сума)->sum() = замовлення.платежі@pre->select(п | п.вид = ВидПлатежу::повернення)->collect(п | п.сума.сума)->sum() + сума
кінець
"""
FULL_REFUND = ("    якщо замовлення.платежі->notEmpty():\n      створити п : Платіж\n      встановити п.вид := ВидПлатежу::повернення\n"
               "      встановити п.сума := гроші(замовлення.сумаЗначення, замовлення.продавець.мінімальнаСума.валюта)\n")
REST = FULL_REFUND.replace(
    "гроші(замовлення.сумаЗначення,",
    "гроші(замовлення.сумаЗначення - замовлення.платежі->select(х | х.вид = ВидПлатежу::повернення and х <> п)"
    "->collect(х | х.сума.сума)->sum(),")

BOOK_PAYMENTS = list(mv.DIMS["платежі"])
mv.PAYMENTS.update({
    "оплата+часткове": [("оплата", 225, "UAH"), ("повернення", 100, "UAH")],
    "оплата+часткове×2": [("оплата", 225, "UAH"), ("повернення", 100, "UAH"), ("повернення", 100, "UAH")],
    "оплата+часткове+залишок": [("оплата", 225, "UAH"), ("повернення", 100, "UAH"), ("повернення", 125, "UAH")],
    "оплата+часткове×2+залишок": [("оплата", 225, "UAH"), ("повернення", 100, "UAH"), ("повернення", 100, "UAH"),
                                 ("повернення", 25, "UAH")],
    "оплата+понад оплату": [("оплата", 225, "UAH"), ("повернення", 100, "UAH"), ("повернення", 225, "UAH")],
})
_calls, _abstract = mv.calls, mv.abstract
NAMES = {str(sorted((k, a) for k, a, _ in items)): name for name, items in mv.PAYMENTS.items() if "EUR" not in name}


def abstract(w, oid="з1"):
    """Як mv.abstract, але нові набори платежів дістають назви шаблонів простору."""
    key = _abstract(w, oid)
    return key and key[:4] + (NAMES.get(key[4], key[4]),)


mv.abstract = abstract


def calls(w):
    z = Ref("з1")
    return _calls(w) + [("частковеПовернення", {"замовлення": z, "сума": x}) for x in (100, 0, 225)]


def validate(folder, ocl, ct, extended):
    folder.mkdir(exist_ok=True)
    mv.VERSIONS["x"] = (ocl, ct)
    mv.OCL, mv.CT = mv.VERSIONS["x"]
    # cmd_explore шукає space_<версія>.json поруч із файлом модуля: спрямовуємо його в теку розвʼязку
    space_name = "space_v7.json" if ocl == mv.VERSIONS["v7"][0] else "space_v6.json"
    mv.__file__ = str(folder / "model_validate.py")
    mv.calls = calls if extended else _calls
    mv.DIMS["платежі"] = list(mv.PAYMENTS) if extended else BOOK_PAYMENTS
    out = {}
    for name, command, js in (("space", mv.cmd_space, folder / space_name),
                              ("explore", mv.cmd_explore, folder / "explore.json")):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            command(str(js))
        out[name] = write(folder / f"{name}.txt", buffer.getvalue()).read_text(encoding="utf-8")
    mv.__file__ = BOOK_FILE
    loaded = [json.loads((folder / n).read_text(encoding="utf-8")) for n in (space_name, "explore.json")]
    for n in (space_name, "explore.json"):          # великі проміжні файли; лишаються текстові звіти
        (folder / n).unlink()
    return (out, *loaded)


def digest(title, result):
    out, space, found = result
    print(f"===== {title}")
    print("   " + out["space"].splitlines()[0])
    alone = [x.strip() for x in out["space"].splitlines() if "НЕ НЕЗАЛЕЖНИЙ" in x]
    print("   незалежності не показано: " + (", ".join(x.split()[0] for x in alone) or "—"))
    line = next(x for x in out["space"].splitlines() if x.strip().startswith("П1_поверненняНеБільшеОплати"))
    print("   " + " ".join(line.split()))
    print("   " + out["explore"].splitlines()[0])
    for x in out["explore"].splitlines():
        if x.startswith(("Допустимі знімки простору", "Досяжні, але недопустимі")):
            print("   " + x[:600])
    tail = out["explore"].split("Допустимі, але недосяжні:")[1].strip().splitlines()
    groups = {}
    for x in tail:
        if x.strip().startswith("("):
            status, method, courier, actual, pays = ast.literal_eval(x.strip())
            groups.setdefault(pays, set()).add(f"{status} ({method})")
    print(f"   допустимі, але недосяжні: {sum(x.strip().startswith('(') for x in tail)}")
    for pays, states in sorted(groups.items()):
        print(f"      платежі «{pays}»: " + ", ".join(sorted(states)))
    notes = sorted({(e["операція"], tuple(e["зі"]), n) for e in found["переходи"] for n in e["зауваження"]}, key=str)
    print(f"   різних зауважень (операція, стан, текст): {len(notes)}")
    for op, state, note in notes[:8]:
        print(f"   зауваження: {op} зі стану {state}: {note}")
    return {tuple(s) for s in found["стани"]}


base_ocl = (P73 / "delivery_v7.ocl").read_text(encoding="utf-8")
base_ct = (P73 / "contracts_v6.ct").read_text(encoding="utf-8").rstrip("\n") + "\n"
ocl8 = write(HERE / "delivery_v8.ocl", sub(base_ocl, P3_OLD, P3_NEW))
ct8a = write(HERE / "contracts_v7a.ct", base_ct + OPERATION)
ct8 = write(HERE / "contracts_v7.ct", sub(base_ct, FULL_REFUND, REST) + OPERATION)

PAYS = "self.платежі->select(п | п.вид = ВидПлатежу::{})->collect(п | п.сума.сума)->sum()"
NEW_INVARIANTS = f"""
context Замовлення
inv Ж10_нескасованеМаєЗалишок:
    (self.статус <> СтатусЗамовлення::скасовано and self.платежі->exists(п | п.вид = ВидПлатежу::повернення))
      implies {PAYS.format("повернення")} < {PAYS.format("оплата")}
inv Ж11_готівкаБезПовернень:
    self.спосібОплати = СпосібОплати::готівка
      implies not self.платежі->exists(п | п.вид = ВидПлатежу::повернення)
"""
ocl9 = write(HERE / "delivery_v9.ocl", sub(ocl8.read_text(encoding="utf-8"), "endpackage", NEW_INVARIANTS + "\nendpackage"))

s7 = digest("v7 (книга)", validate(HERE / "v7", P73 / "delivery_v7.ocl", P73 / "contracts_v6.ct", False))
digest("v8a: нова операція + послаблений П3", validate(HERE / "v8a", ocl8, ct8a, True))
s8 = digest("v8: скасуватиОператором повертає залишок", validate(HERE / "v8", ocl8, ct8, True))
digest("v9: v8 + Ж10, Ж11 (кандидати з недосяжних станів)", validate(HERE / "v9", ocl9, ct8, True))
print(f"нові досяжні стани v8 порівняно з v7: {len(s8 - s7)}")
for state in sorted(s8 - s7, key=str):
    print("  ", state)

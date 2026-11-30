"""Завдання 3.2-1 (унікальність товару в позиціях) і 3.2-2 (пре- й постумови з @pre).

  python solutions/ch03/3.2/task_1_2.py
"""
import re
import sys

from oclkit import ocl, order

sys.stdout.reconfigure(encoding="utf-8")
UNIQ = "self.позиції->isUnique(п | п.товар)"
PRE = "кількість > 0 and ціна >= 0 and self.статус = СтатусЗамовлення::створено"
POST = "self.позиції->size() = self.позиції@pre->size() + 1"

rows = [("SAY", "== Завдання 1. Інваріант І4_товариНеПовторюються"), ("INV", "І4", "Замовлення", UNIQ)]
for name, pos in (("З-1", [(2, 150, "піца"), (1, 89, "сік")]), ("З-5", [(1, 150, "піца"), (2, 150, "піца")]),
                  ("З-6", [(1, 150, "піца")]), ("З-7", [])):
    rows += order(name, pos) + [("CHECK", "І4", name)]
print("\n".join(ocl(rows)))

# --- завдання 2, крок А: що робить сам рушій ---
rows = [("SAY", "== Завдання 2. А: обчислення постумови з @pre засобами рушія"),
        ("PRE", "pre", "Замовлення", "додатиПозицію", PRE), ("POST", "post", "Замовлення", "додатиПозицію", POST)]
rows += order("З-1", [(2, 150, "піца")])
rows += [("OBJ", "нова", "ПозиціяЗамовлення"), ("SET", "нова", "кількість", 1), ("SET", "нова", "ціна", 40),
         ("ADD", "З-1", "позиції", "нова"), ("POSTENGINE", "post", "З-1")]
print("\n".join(ocl(rows)))


# --- крок Б: власний код — знімок стану й підстановка значень @pre ---
def check_operation(label, mutate):
    """pre → знімок → операція → значення кожного підвиразу «…@pre->size()» зі знімка → перевірка post."""
    base = order("З", [(2, 150, "піца")])
    pre_parts = sorted(set(re.findall(r"(self[\w.]*)@pre(->size\(\))", POST)))
    rows = base + [("INV", "pre", "Замовлення", PRE.replace("кількість > 0 and ціна >= 0 and ", "")), ("CHECK", "pre", "З"),
                   ("SNAP", "знімок", "З")] + mutate
    rows += [("EVAL", f"@pre{i}", "знімок", expr + op) for i, (expr, op) in enumerate(pre_parts)]
    out = ocl(rows)
    post = POST
    for i, (expr, op) in enumerate(pre_parts):
        value = next(l.split("\t")[2] for l in out if l.startswith(f"EVAL\t@pre{i}\t"))
        post = post.replace(f"{expr}@pre{op}", value)
    out2 = ocl(base + mutate + [("INV", "post", "Замовлення", post), ("CHECK", "post", "З")])
    ok = next(l.split("\t")[3] for l in out2 if l.startswith("CHECK\tpost"))
    pre_ok = next(l.split("\t")[3] for l in out if l.startswith("CHECK\tpre"))
    print(f"   {label:<44} pre: {pre_ok:<6} post після підстановки «{post}»: {ok}")


def add(n):
    rows = []
    for i in range(n):
        rows += [("OBJ", f"н{i}", "ПозиціяЗамовлення"), ("SET", f"н{i}", "кількість", 1), ("SET", f"н{i}", "ціна", 40),
                 ("ADD", "З", "позиції", f"н{i}")]
    return rows


print("== Завдання 2. Б: знімок і підстановка")
check_operation("коректна реалізація (додає одну позицію)", add(1))
check_operation("дефект: нічого не додає", add(0))
check_operation("дефект: додає двічі", add(2))
check_operation("дефект: збільшує кількість замість додавання", [("SET", "З-п1", "кількість", 3)])
check_operation("дефект: додає позицію й псує ціну наявної", add(1) + [("SET", "З-п1", "ціна", 0)])

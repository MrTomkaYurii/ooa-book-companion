"""Завдання 3.3-4. Автомати «Замовлення» і «Платіж», що обмінюються повідомленнями асинхронно.

  python solutions/ch03/3.3/two_machines.py

Кожен автомат має власну чергу FIFO. Зовнішні джерела: платіжний провайдер (платіжПідтверджено → черга
платежу) і таймер замовлення (after(15 хв) → черга замовлення). Повідомлення між контекстами:
ЗамовленняОплачено (Платежі → Замовлення), замовленняСкасовано (Замовлення → Платежі).
Скрипт перебирає ВСІ порядки обробки (С5а, С5б та проміжні) і перевіряє в кожному кінцевому стані
інваріант: гроші в платформи залишаються тоді й лише тоді, коли замовлення не скасоване.
Таблиці переходів беруться з .puml.
"""
import sys
from pathlib import Path

ТУТ = Path(__file__).resolve().parent
КОРІНЬ = ТУТ.parents[2]
sys.path.insert(0, str(КОРІНЬ / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
import sm_exec_uk as sm_exec  # noqa: E402


def table(path):
    return {(t["src"], t["trigger"]): (t["dst"], t["effect"]) for t in sm_exec.load(path)[0]
            if t["src"] != "[*]" and t["dst"] != "[*]"}


ORDER = table(КОРІНЬ / "chapters/ch03/code/frozen-uk/order_states_exec_v2.puml")
PAYMENT = table(ТУТ / "payment_states.puml")
NAIVE = {k: v for k, v in PAYMENT.items() if k[1] != "замовленняСкасовано" and k[0] != "анульовано"}


def explore(payment_table, orders_scenario):
    start = ("створено", "очікується", (), (), tuple(orders_scenario["external"]), 0, 0)
    seen, final, stack = set(), {}, [(start, [])]
    while stack:
        state, path = stack.pop()
        if (state, ()) in seen:
            continue
        seen.add((state, ()))
        order, pay, qo, qp, pending, charged, refunded = state
        moves = []
        # зовнішня подія може надійти у чергу свого отримувача будь-якої миті
        for i, (target, ev) in enumerate(pending):
            rest = pending[:i] + pending[i + 1:]
            nxt = (order, pay, qo + (ev,), qp, rest, charged, refunded) if target == "order"                 else (order, pay, qo, qp + (ev,), rest, charged, refunded)
            moves.append((f"надійшло: {ev}", nxt))
        if qp:
            ev = qp[0]
            n_pay, n_qo, c, r, note = pay, qo, charged, refunded, "відкинуто"
            if ev == "платіжПідтверджено":
                c += 1                      # провайдер уже списав гроші незалежно від стану платежу
            if (pay, ev) in payment_table:
                n_pay, effect = payment_table[(pay, ev)]
                note = n_pay
                if "ЗамовленняОплачено" in effect:
                    n_qo = qo + ("платіжПідтверджено",)
                if "ініціюватиПовернення" in effect:
                    r += 1
            moves.append((f"Платіж: {ev} → {note}", (order, n_pay, n_qo, qp[1:], pending, c, r)))
        if qo:
            ev = qo[0]
            n_order, n_qp, note = order, qp, "відкинуто"
            if (order, ev) in ORDER:
                n_order = ORDER[(order, ev)][0]
                note = n_order
                if n_order == "скасовано":
                    n_qp = qp + ("замовленняСкасовано",)
            moves.append((f"Замовлення: {ev} → {note}", (n_order, pay, qo[1:], n_qp, pending, charged, refunded)))
        if not moves:
            final.setdefault((order, pay, charged, refunded), path)
        for label, nxt in moves:
            stack.append((nxt, path + [label]))
    return len(seen), final


SCENARIOS = {
    "С5: тайм-аут і підтвердження оплати одночасно": {"external": [("order", "after(15 хв)"), ("payment", "платіжПідтверджено")]},
    "клієнт скасовує, поки оплата в дорозі": {"external": [("order", "скасувати"), ("payment", "платіжПідтверджено")]},
}
for name, table_name, tbl in (("з рішенням 3", "повний автомат платежу", PAYMENT),
                              ("без рішення 3", "платіж не реагує на скасування", NAIVE)):
    print(f"===== {table_name} ({name})")
    for title, scenario in SCENARIOS.items():
        states, final = explore(tbl, scenario)
        print(f"== {title}: досяжних конфігурацій {states}, кінцевих результатів {len(final)}")
        for (order, pay, charged, refunded), path in sorted(final.items()):
            kept = charged - refunded
            ok = (kept > 0) == (order != "скасовано")
            print(f"   замовлення={order:<10} платіж={pay:<11} списано {charged}, повернень {refunded} → "
                  f"інваріант {'виконано' if ok else 'ПОРУШЕНО'}")
            for step in path:
                print(f"        {step}")

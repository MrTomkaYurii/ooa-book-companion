"""Підрозділ 9.3.4. Монітор «двійника доставки»: модель аналізу (автомат v6) під час виконання.

Потік подій платформи (журнал кількох замовлень, перемежований у часі) подається в інтерпретатор
ієрархічних автоматів tools/hsm.py (семантика PSSM, підрозділ 6.3). Для кожного замовлення монітор
веде окремий екземпляр автомата й фіксує розбіжності моделі й реальності:

  Р1 — подія відкинута: у поточній конфігурації моделі вона неможлива (дефект системи або моделі);
  Р2 — подія відкладена довше за поріг (очікування, яке модель дозволяє, але бізнес — ні);
  Р3 — модель перейшла за подією часу (after), а реальна система далі надсилає події замовлення
       («двійник розійшовся з оригіналом»);
  Р4 — замовлення не завершене на кінець журналу довше за SLA.

  python chapters/ch09/code/p93/twin_monitor.py            # out/twin_report.txt, out/twin_report.json

Журнал подій — синтетичний (out/twin_events.json створюється скриптом), побудований так, щоб
містити і нормальні потоки (ш1, ш2 з 6.3), і відхилення, характерні для експлуатації.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BOOK = HERE.parents[2]
sys.path.insert(0, str(BOOK.parent / "tools" / "vendor"))
from hsm import Machine, Run  # noqa: E402

SM = BOOK / "ch06/code/p63/order_states_v6.puml"
OUT = HERE / "out"
DEFER_LIMIT, SLA = 10, 90  # хв

# (час, замовлення, подія); контекст замовлень — спосіб оплати
ORDERS = {"З-101": "картка", "З-102": "готівка", "З-103": "картка", "З-104": "готівка",
          "З-105": "картка", "З-106": "картка"}
EVENTS = [
    (0, "З-101", "оформити"), (1, "З-102", "оформити"), (2, "З-101", "платіжПідтверджено"),
    (3, "З-103", "оформити"), (4, "З-102", "продавецьПрийняв"), (5, "З-101", "продавецьПрийняв"),
    (6, "З-101", "прийнятиПризначення"), (7, "З-102", "прийнятиПризначення"),
    (8, "З-104", "оформити"), (9, "З-104", "платіжПідтверджено"),        # готівка: платіж неможливий
    (10, "З-105", "оформити"), (11, "З-105", "платіжПідтверджено"), (12, "З-105", "продавецьПрийняв"),
    (14, "З-104", "продавецьПрийняв"),
    (15, "З-105", "прийнятиПризначення"),
    (16, "З-105", "курʼєрЗабрав"),                                         # раніше, ніж готово: відкладається
    (20, "З-106", "оформити"),
    (24, "З-103", "платіжПідтверджено"),                                   # після таймауту 15 хв: розбіжність
    (25, "З-101", "продавецьПозначивГотовим"), (26, "З-102", "продавецьПозначивГотовим"),
    (28, "З-103", "продавецьПрийняв"),
    (30, "З-101", "курʼєрЗабрав"), (31, "З-102", "курʼєрЗабрав"),
    (35, "З-104", "прийнятиПризначення"),
    (38, "З-105", "продавецьПозначивГотовим"),
    (40, "З-104", "підтвердитиДоставку"),                                  # курʼєр ще не забрав
    (52, "З-102", "підтвердитиДоставку"), (55, "З-101", "підтвердитиДоставку"),
    (61, "З-105", "підтвердитиДоставку"),
]
END = 130


def last_status(r):
    """Останній стан моделі (листові стани) до завершення автомата."""
    for e in reversed(r.events_log):
        if e["після"] and not e["після"].startswith("⊙"):
            return e["після"]
        if "→" in e["результат"]:
            dsts = [x.split("→")[-1] for x in e["результат"].split("; ")]
            dsts = [d for d in dsts if d != "[*]" and not d.startswith("⊙")]
            if dsts:
                return dsts[-1] + " (завершено)"
    return r.status()


def main():
    OUT.mkdir(exist_ok=True)
    (OUT / "twin_events.json").write_text(json.dumps({"замовлення": ORDERS, "події": EVENTS}, ensure_ascii=False,
                                                     indent=0), encoding="utf-8")
    m = Machine(str(SM))
    runs, findings, last_seen = {}, [], {}
    for tm, oid, ev in EVENTS:
        if oid not in runs:
            runs[oid] = Run(m, {"спосібОплати": ORDERS[oid]})
        r = runs[oid]
        r.advance(tm)
        if not r.started:
            r.start(ev)
            last_seen[oid] = tm
            continue
        status_before = last_status(r)
        n0 = len(r.events_log)
        r.dispatch(ev)
        res = r.events_log[n0]["результат"] if len(r.events_log) > n0 else "?"
        timed_out = any(e["джерело"] == "час" and "скасовано" in e["результат"] for e in r.events_log[:n0])
        if res == "відкинуто":
            code = "Р3" if timed_out else "Р1"
            findings.append({"код": code, "час": tm, "замовлення": oid, "подія": ev, "стан_моделі": status_before})
        elif res == "відкладено":
            r._deferred_at = getattr(r, "_deferred_at", {}) | {ev: tm}
        else:
            for dev, t0 in list(getattr(r, "_deferred_at", {}).items()):
                if dev not in r.deferred:
                    if tm - t0 > DEFER_LIMIT:
                        findings.append({"код": "Р2", "час": tm, "замовлення": oid, "подія": dev,
                                         "стан_моделі": f"відкладено {tm - t0} хв"})
                    del r._deferred_at[dev]
        last_seen[oid] = tm
    for oid, r in runs.items():
        r.advance(END)
        st = last_status(r)
        if "(завершено)" not in st and st not in ("доставлено", "скасовано") and END - min(
                t for t, o, _ in EVENTS if o == oid) > SLA:
            findings.append({"код": "Р4", "час": END, "замовлення": oid, "подія": "—", "стан_моделі": st})
    lines = ["Монітор двійника доставки: автомат order_states_v6.puml, журнал out/twin_events.json",
             f"Замовлень {len(ORDERS)}, подій {len(EVENTS)}, кінець журналу {END} хв", "",
             "Кінцевий стан моделі для кожного замовлення:"]
    for oid, r in runs.items():
        lines.append(f"  {oid} ({ORDERS[oid]}): {last_status(r)}")
    lines += ["", "Розбіжності моделі й реальності:"]
    for f in sorted(findings, key=lambda f: (f["час"], f["замовлення"])):
        lines.append(f"  {f['код']}  t={f['час']:>3}  {f['замовлення']}  подія «{f['подія']}»  модель: {f['стан_моделі']}")
    cnt = {}
    for f in findings:
        cnt[f["код"]] = cnt.get(f["код"], 0) + 1
    lines.append(f"Разом: {cnt}")
    (OUT / "twin_report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (OUT / "twin_report.json").write_text(json.dumps({"findings": findings, "final": {o: last_status(r) for o, r in runs.items()}},
                                                     ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

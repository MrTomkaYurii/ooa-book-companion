"""Завдання 3.3-2 і 3.3-3. Відповідність коду v2/order.py моделі order_states.puml.

  python solutions/ch03/3.3/conformance_v2.py

1) Конвеєрна перевірка: переходи (разом з переходами без тригерів) і відкладені події моделі й коду.
2) Поведінка: усі 30 клітинок матриці «стан × подія» (лістинг 3.15).
3) Траса сценарію С4 з розрізненням команд і сигналів.
"""
import ast
import re
import sys
from pathlib import Path

ТУТ = Path(__file__).resolve().parent
КОРІНЬ = ТУТ.parents[2]
sys.path.insert(0, str(КОРІНЬ / "tools"))
sys.path.insert(0, str(ТУТ / "v2"))
import sm_exec_uk as sm_exec  # noqa: E402
from model_ci import code_transitions, puml_transitions  # noqa: E402
import order as код  # noqa: E402

МОДЕЛЬ = ТУТ / "v2/models/order_states.puml"
КОД = ТУТ / "v2/order.py"


def model_deferred(path):
    return {(m.group(1), m.group(2)) for m in
            re.finditer(r"^\s*state\s+(\S+)\s*:\s*defer\s*/\s*(\S+)", path.read_text(encoding="utf-8"), re.M)}


def code_deferred(path, table="ВІДКЛАДЕНІ"):
    values = {}
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            values.update({s.targets[0].id: s.value.value for s in node.body
                           if isinstance(s, ast.Assign) and isinstance(s.value, ast.Constant)})
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == table:
            return {(values[k.attr], e.value) for k, v in zip(node.value.keys, node.value.values) for e in v.elts}
    return set()


def pipeline(model_path):
    problems = []
    m, c = puml_transitions(model_path), code_transitions(КОД, "ПЕРЕХОДИ")
    problems += [f"перехід лише в коді:   {s} --{e or '⟨завершення⟩'}--> {t}" for s, e, t in sorted(c - m)]
    problems += [f"перехід лише в моделі: {s} --{e or '⟨завершення⟩'}--> {t}" for s, e, t in sorted(m - c)]
    md, cd = model_deferred(model_path), code_deferred(КОД)
    problems += [f"defer лише в коді:   {s}: {e}" for s, e in sorted(cd - md)]
    problems += [f"defer лише в моделі: {s}: {e}" for s, e in sorted(md - cd)]
    return len(m), len(md), problems


def model_cell(trans, behav, state, event):
    log = []
    m = sm_exec.Machine(trans, behav, lambda t, s: log.append(s))
    m.state = state
    m.put(1, event)
    m.step()
    if any("ВІДКЛАДЕНО" in x for x in log):
        return "відкладено", state
    if any("ВІДКИНУТО" in x for x in log):
        return "відкинуто", state
    return "перехід", m.state


def code_cell(state, event):
    з = код.Замовлення("З")
    з.статус = код.S(state)
    try:
        з.обробити(event)
    except код.КомандуВідхилено:
        pass
    _ev, kind, new = з.журнал[0]
    return kind, new


def trace_model(trans, behav, external):
    result = []

    def log(t, s):
        x = re.search(r"RTC-крок: подія «(.+?)»: \S+ → (\S+)", s)
        if x:
            result.append((x.group(1), "перехід", x.group(2)))
        x = re.search(r"RTC-крок: подія завершення стану (\S+) → (\S+)", s)
        if x and x.group(2) != "[*]":
            result.append(("", "перехід", x.group(2)))
        x = re.search(r"подія «(.+?)» у стані ([^:]+):.*?(ВІДКЛАДЕНО|ВІДКИНУТО)", s)
        if x:
            result.append((x.group(1), "відкладено" if x.group(3) == "ВІДКЛАДЕНО" else "відкинуто", x.group(2)))

    machine = sm_exec.Machine(trans, behav, log)

    def finished(t, s):
        x = re.search(r"подію «(.+?)» відкинуто: автомат завершено", s)
        if x:
            result.append((x.group(1), "відкинуто", machine.timeline[-2][1]))
        else:
            log(t, s)

    machine.log = finished
    machine.run(external)
    return result


def trace_code(external, cooking_done_at):
    """Зовнішні події в порядку часу; завершення приготування настає в cooking_done_at."""
    з = код.Замовлення("З-5")
    replies = []
    for _t, event in sorted(external + [(cooking_done_at, код.ЗАВЕРШЕННЯ)]):
        if event == код.ЗАВЕРШЕННЯ and з.статус != код.S.ГОТУЄТЬСЯ:
            continue   # приготування перервано виходом зі стану — події завершення не буде
        try:
            з.обробити(event)
        except код.КомандуВідхилено as e:
            replies.append(str(e))
    return з.журнал, replies


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    print("== 1. Конвеєрна перевірка модель ↔ код")
    n, d, problems = pipeline(МОДЕЛЬ)
    print(f"   переходів (з переходом без тригера): {n}; відкладених подій: {d}; розбіжностей: {len(problems)}")
    for p in problems:
        print("   " + p)
    text = МОДЕЛЬ.read_text(encoding="utf-8")
    for label, old, new in (("прибрано defer", "state готується : defer / курʼєрЗабрав\n", ""),
                            ("прибрано перехід без тригера", "готується --> готово\n", "")):
        f = ТУТ / "v2/ci/_mutant.puml"
        f.write_text(text.replace(old, new), encoding="utf-8")
        found = pipeline(f)[2]
        print(f"   негативна перевірка «{label}»: " + ("; ".join(found) or "НЕ ВИЯВЛЕНО"))
        f.unlink()

    print("== 2. Матриця «стан × подія»: модель і код")
    trans, behav = sm_exec.load(МОДЕЛЬ)
    states = ["створено", "оплачено", "готується", "готово", "переданоКурʼєру"]
    events = sorted({t["trigger"] for t in trans if t["trigger"] and t["src"] != "[*]"})
    same, diffs = 0, []
    for s in states:
        for e in events:
            mk, ms = model_cell(trans, behav, s, e)
            ck, cs = code_cell(s, e)
            normal = "відкинуто" if ck == "відхилено" else ck
            if (mk, ms) == (normal, cs):
                same += 1
            else:
                diffs.append(f"{s} × {e}: модель {mk} {ms}; код {ck} {cs}")
    rejected = [(s, e) for s in states for e in events if code_cell(s, e)[0] == "відхилено"]
    print(f"   клітинок {len(states) * len(events)}: однаковий стан і спосіб обробки — {same}; різних — {len(diffs)}")
    for x in diffs:
        print("   " + x)
    print(f"   з відкинутих у моделі код відхиляє як команди з відповіддю клієнту: {len(rejected)}")

    c4 = [(5, "платіжПідтверджено"), (6, "продавецьПрийняв"), (20, "курʼєрЗабрав"), (25, "скасувати"),
          (40, "підтвердитиДоставку")]
    late = [(5, "платіжПідтверджено"), (6, "продавецьПрийняв"), (28, "курʼєрЗабрав"), (30, "скасувати"),
            (40, "підтвердитиДоставку")]
    for title, external in (("== 3а. Сценарій С4 з часами книги (приготування триває з 6 до 26 хв)", c4),
                            ("== 3б. С4: курʼєр забирає після готовності, скасування — вже в дорозі", late)):
        print(title)
        tm = trace_model(trans, behav, external)
        tc, replies = trace_code(external, cooking_done_at=26)
        print(f"   {'модель':<58}код")
        show = lambda r: f"{r[0] or '⟨завершення⟩'} | {r[1]} | {r[2]}" if r else "—"
        for i in range(max(len(tm), len(tc))):
            print(f"   {show(tm[i] if i < len(tm) else None):<58}{show(tc[i] if i < len(tc) else None)}")
        norm = [(e, "відкинуто" if k == "відхилено" else k, st) for e, k, st in tc]
        print(f"   траси збігаються (відхилення вважається відкиданням): {norm == tm}")
        print("   відповіді клієнту: " + ("; ".join(replies) or "немає"))


if __name__ == "__main__":
    main()

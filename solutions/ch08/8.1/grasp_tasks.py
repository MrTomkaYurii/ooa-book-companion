"""Завдання 8.1-1, 2, 3, 4, 6. Варіанти проєкту v2 і їх перевірка книжковим grasp_check.py.

  python solutions/ch08/8.1/grasp_tasks.py

Книжковий засіб і проєкт не змінено: варіанти .grasp створюються заміною рядків у копії, а нове
правило (завдання 4) реалізовано тут поверх функцій засобу.
"""
import collections
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P81 = ROOT / "chapters/ch08/code/p81-uk"
sys.path.insert(0, str(P81))
import grasp_check as gc  # noqa: E402
from ssd_check_uk import parse_contracts  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
V2 = (P81 / "design_v2_grasp.grasp").read_text(encoding="utf-8")


def write(name, text):
    path = HERE / name
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def sub(text, old, new, count=1):
    assert text.count(old) >= 1, old
    return text.replace(old, new, count)


def operation_block(text, op):
    start = text.index(f"операція {op}\n")
    end = text.find("\nоперація ", start + 1)
    return start, len(text) if end < 0 else end + 1


def edit(text, op, old, new):
    start, end = operation_block(text, op)
    return text[:start] + sub(text[start:end], old, new) + text[end:]


def report(title, path, show=3):
    findings, metrics, owner, _ = gc.check(gc.Design(path))
    by = collections.Counter(f[0] for f in findings)
    print(f"-- {title} ({path.name}): " + ", ".join(f"{r} {by.get(r, 0)}" for r in ("К1", "П1", "Т1", "Е1", "З1")))
    print("   обовʼязки: " + ", ".join(f"{k} {len(v)}" for k, v in sorted(owner.items(), key=lambda x: -len(x[1]))))
    for rule, op, _, message in findings[:show]:
        print(f"   [{rule}] {op}: {message}")
    return findings, metrics


def compare(a, b):
    old, new = gc.check(gc.Design(a))[1], gc.check(gc.Design(b))[1]
    for key in old:
        mark = "" if old[key] == new[key] else "  ← змінилося"
        print(f"   {key:48} {old[key]:>6} {new[key]:>6}{mark}")


BASE = P81 / "design_v2_grasp.grasp"

# ============================================================ 1. Поліморфізм станів
print("===== Завдання 1. Класи станів (за автоматом 6.3)")
STATE_OPS = {  # операція: (клас стану, новий статус або None, якщо статус не змінюється)
    "платіжПідтверджено": ("СтанСтворено", "оплачено"), "скасуватиНеоплачене": ("СтанСтворено", "скасовано"),
    "прийнятиЗамовлення": ("СтанДоПриготування", "готується"), "позначитиГотовим": ("СтанВиконання", "готово"),
    "забратиЗамовлення": ("СтанВиконання", "переданоКурʼєру"),
    "підтвердитиДоставку": ("СтанПереданоКурʼєру", "доставлено"),
    "скасуватиЗамовлення": ("СтанДоПриготування", "скасовано"), "скасуватиОператором": ("СтанВиконання", "скасовано"),
}


def state_design(state_sets_status):
    text = V2
    classes = sorted({s for s, _ in STATE_OPS.values()}) + ["СтанСкасовано", "СтанДоставлено"]
    text = sub(text, "клас Годинник «fabrication»\n",
               "клас Годинник «fabrication»\n" + "".join(f"клас {c} «fabrication»\n" for c in classes))
    for op, (state, status) in STATE_OPS.items():
        start, end = operation_block(text, op)
        block = text[start:end]
        line = next(x for x in block.splitlines() if "[встановити Замовлення.статус]" in x)
        sender, rest = line.strip().split(" -> Замовлення : ", 1)
        message = rest.split(" [")[0]
        name = message.split("(")[0]
        new = [f"  {sender} -> Замовлення : {message}", f"  Замовлення -> {state} : {name}(замовлення)"]
        if state_sets_status:
            new.append(f"  Замовлення -> {state} : вставитиСтатус({status}) [встановити Замовлення.статус]")
        else:
            new.append(f"  {state} -> Замовлення : змінитиСтан({status}) [встановити Замовлення.статус]")
        text = text[:start] + block.replace(line, "\n".join(new)) + text[end:]
    return text


a = write("design_v3_state.grasp", state_design(False))
b = write("design_v3_state_sets_status.grasp", state_design(True))
report("стан вирішує, статус змінює Замовлення", a)
print("   порівняння з v2:")
compare(BASE, a)
report("альтернатива: статус «встановлює» обʼєкт стану", b, show=2)

# ============================================================ 2. Фабрика
print("===== Завдання 2. ФабрикаЗамовлень")
text = sub(V2, "клас Годинник «fabrication»\n", "клас Годинник «fabrication»\nклас ФабрикаЗамовлень «fabrication»\n")
text = edit(text, "оформитиЗамовлення", "КонтролерОформлення -> Клієнт : оформити(",
            "КонтролерОформлення -> ФабрикаЗамовлень : оформити(клієнт, ")
text = edit(text, "оформитиЗамовлення", "  Клієнт -> Замовлення : «create»", "  ФабрикаЗамовлень -> Замовлення : «create»")
factory = write("design_v2_factory.grasp", text)
report("фабрика замість Клієнта", factory)
compare(BASE, factory)
text = edit(text, "оформитиЗамовлення",
            "[створити Замовлення; звʼязати Замовлення.клієнт, Замовлення.продавець; встановити Замовлення.спосібОплати, Замовлення.статус]",
            "[створити Замовлення]\n  ФабрикаЗамовлень -> ФабрикаЗамовлень : заповнити(з) [звʼязати Замовлення.клієнт, "
            "Замовлення.продавець; встановити Замовлення.спосібОплати, Замовлення.статус]")
report("фабрика сама заповнює нове замовлення", write("design_v2_factory_fills.grasp", text), show=6)

# ============================================================ 3. Диспетчер курʼєрів
print("===== Завдання 3. Вибір найближчого вільного курʼєра")
ct = gc.CT.read_text(encoding="utf-8")
start = ct.index("операція прийнятиЗамовлення(")
end = ct.index("\nкінець", start)
block = ct[start:end]
block = sub(block, "зміни: Замовлення.статус", "зміни: Замовлення.статус, Доставка.курʼєр")
block = sub(block, "    встановити замовлення.статус := СтатусЗамовлення::готується",
            "    встановити замовлення.статус := СтатусЗамовлення::готується\n"
            "    нехай д := замовлення.доставка\n"
            "    нехай к := Курʼєр.allInstances()->select(х | х.доставки->forAll(м | м.фактичнийЧас <> null))"
            "->sortedBy(х | х.відстаньДо(замовлення.продавець.адреса))->first()\n"
            "    звʼязати д.курʼєр := к")
block = sub(block, "  post Q2_безКурʼєра: замовлення.доставка.курʼєр = null",
            "  post Q2_курʼєраПризначено: замовлення.доставка.курʼєр <> null")
new_ct = write("contracts_v6_dispatch.ct", ct[:start] + block + ct[end:])
_, contracts, _ = parse_contracts(str(new_ct))
before = {c.name: gc.duties(c) for c in gc.CONTRACTS}
after = {c.name: gc.duties(c) for c in contracts}
print(f"   duties прийнятиЗамовлення було: {[gc.fmt(d) for d in before['прийнятиЗамовлення']]}")
print(f"   стало: {[gc.fmt(d) for d in after['прийнятиЗамовлення']]}")
original = gc.CONTRACTS
gc.CONTRACTS = contracts
DECL = "клас Годинник «fabrication»\nклас ДиспетчерКурʼєрів «fabrication»\nклас РепозиторійКурʼєрів «repository»\n"
OLD = "  КонтролерКухні -> Замовлення : прийняти() [встановити Замовлення.статус]"
returns = OLD + """
  КонтролерКухні -> ДиспетчерКурʼєрів : найближчийВільний(замовлення)
  ДиспетчерКурʼєрів -> РепозиторійКурʼєрів : вільні()
  КонтролерКухні -> Замовлення : призначитиКурʼєра(курʼєр)
  Замовлення -> Доставка : призначити(курʼєр) [звʼязати Доставка.курʼєр]"""
assigns = OLD + """
  КонтролерКухні -> ДиспетчерКурʼєрів : призначитиНайближчого(замовлення)
  ДиспетчерКурʼєрів -> РепозиторійКурʼєрів : вільні()
  ДиспетчерКурʼєрів -> ДиспетчерКурʼєрів : звʼязатиКурʼєра(курʼєр) [звʼязати Доставка.курʼєр]"""
for title, name, steps in (("диспетчер обирає, звʼязок створює Доставка", "design_v2_dispatch.grasp", returns),
                           ("диспетчер сам створює звʼязок", "design_v2_dispatch_links.grasp", assigns)):
    text = edit(sub(V2, "клас Годинник «fabrication»\n", DECL), "прийнятиЗамовлення", OLD, steps)
    report(title, write(name, text), show=4)
gc.CONTRACTS = original

# ============================================================ 4. Перевірки передумов
print("===== Завдання 4. Правила П2 і Е2 для передумов")


def owners(contract, ast):
    """Класи, чиї АТРИБУТИ читає умова (навігація ролями сама по собі власника не визначає)."""
    env = {}
    for name, kind in contract.params:
        env[name] = "ПозиціїКошика" if "Tuple" in kind or "Sequence" in kind else kind
    found = set()

    def walk(node, scope):
        if not isinstance(node, tuple):
            return None
        kind = node[0]
        if kind == "var":
            return scope.get(node[1])
        if kind == "nav":
            base, name = walk(node[1], scope), node[2]
            if base == "ПозиціїКошика":
                return {"товар": "Товар", "кількість": None}.get(name)
            if base in gc.DOM["datatypes"]:
                return None
            if (base, name) in gc.MODEL.roles:
                return gc.MODEL.roles[(base, name)][3]
            if (base, name) in gc.DEFS:
                found.add(base)
                return None
            attribute = gc.MODEL.attrs(base).get(name) if base else None
            if attribute:
                found.add(base)
                return attribute["type"]
            return None
        if kind == "iter":
            inner = walk(node[1], scope)
            walk(node[4], {**scope, (node[3] or "_it"): inner})
            return inner if node[2] in ("select", "reject", "any") else None
        result = None
        for child in node[1:]:
            for item in (child if isinstance(child, list) else [child]):
                value = walk(item, scope) if isinstance(item, tuple) else None
                result = result or value
        return result if kind == "coll" else None

    walk(ast, env)
    return found


def check_preconditions(path, only=None):
    design = gc.Design(path)
    contracts = {c.name: c for c in gc.CONTRACTS}
    findings = []
    total = 0
    for op, steps in design.ops.items():
        if only and op not in only:
            continue
        assigned = {cls: step["to"] for step in steps for kind, cls, _ in step["duties"] if kind == "перевірити"}
        for name, ast, _, _ in contracts[op].pre:
            total += 1
            who = assigned.get(name)
            data = owners(contracts[op], ast)
            if who is None:
                findings.append(("П2", op, name, f"перевірку не призначено (дані: {', '.join(sorted(data)) or 'лише параметри'})"))
            elif data and who not in data:
                findings.append(("Е2", op, name, f"перевіряє {who}, а дані — у {', '.join(sorted(data))}"))
    return total, findings


total, found = check_preconditions(BASE)
by = collections.Counter(f[0] for f in found)
print(f"   v2: передумов {total}; П2 {by.get('П2', 0)}, Е2 {by.get('Е2', 0)}")
OP = {"оформитиЗамовлення"}
STATUS_CHECKS = "перевірити П1_непорожнє, П2_одинПродавець, П3_кількістьДодатна"
anchor = "  КонтролерОформлення -> Клієнт : оформити(продавець, позиції, адреса, спосібОплати)\n"
for variant, who in (("Продавець", "Продавець"), ("Замовлення", "Замовлення"), ("Клієнт", "Клієнт")):
    if who == "Замовлення":
        line = anchor + "  Клієнт -> Замовлення : перевіритиМінімальнуСуму(позиції) [перевірити П4_мінімальнаСума]\n"
    elif who == "Клієнт":
        line = anchor.rstrip("\n") + " [перевірити П4_мінімальнаСума]\n"
    else:
        line = anchor + "  Клієнт -> Продавець : перевіритиМінімальнуСуму(позиції) [перевірити П4_мінімальнаСума]\n"
    path = write(f"design_v2_p4_{variant}.grasp", edit(V2, "оформитиЗамовлення", anchor, line))
    _, found = check_preconditions(path, OP)
    p4 = [f for f in found if f[2] == "П4_мінімальнаСума"]
    findings = gc.check(gc.Design(path))[0]
    print(f"   П4 перевіряє {variant:11}: {'порушень П2/Е2 немає' if not p4 else p4[0][0] + ' — ' + p4[0][3]}; "
          f"порушень К1–З1: {len(findings)}")
path = write("design_v2_p4_Продавець_від_контролера.grasp", edit(
    V2, "оформитиЗамовлення", anchor,
    "  КонтролерОформлення -> Продавець : перевіритиМінімальнуСуму(позиції) [перевірити П4_мінімальнаСума]\n" + anchor))
p4 = [f for f in check_preconditions(path, OP)[1] if f[2] == "П4_мінімальнаСума"]
print(f"   П4 перевіряє Продавець, викликає контролер: {'порушень П2/Е2 немає' if not p4 else p4[0][3]}; "
      f"порушень К1–З1: {len(gc.check(gc.Design(path))[0])}")
for message in (f for f in gc.check(gc.Design(HERE / "design_v2_p4_Продавець.grasp"))[0]):
    print(f"   варіант «Клієнт → Продавець»: [{message[0]}] {message[3]}")
print("   дані кожної передумови оформлення: "
      + "; ".join(f"{n}: {', '.join(sorted(owners(c, a))) or 'лише параметри'}"
                  for c in gc.CONTRACTS if c.name in OP for n, a, _, _ in c.pre))

# ============================================================ 6. Діаграми та DCD
print("===== Завдання 6. Проєктні діаграми й порівняння з моделлю")
out = HERE / "puml"
out.mkdir(exist_ok=True)
design = gc.Design(BASE)
for op in design.ops:
    (out / f"{op}.puml").write_text(gc.puml_sequence(design, op, op), encoding="utf-8", newline="\n")
dcd = gc.puml_dcd(design, "dcd_v2")
(out / "dcd_v2.puml").write_text(dcd, encoding="utf-8", newline="\n")
print(f"   діаграм послідовності {len(design.ops)}, плюс діаграма проєктних класів")
pairs = {(s["from"], s["to"]) for steps in design.ops.values() for s in steps if s["from"] not in ("Система", s["to"])}
domain = set(gc.DOM["classes"])
used = collections.Counter()
for association in gc.DOM["assocs"]:
    x, y = association["a"], association["b"]
    forward, backward = (x, y) in pairs, (y, x) in pairs
    state = "обидва напрями" if forward and backward else f"{x} → {y}" if forward else f"{y} → {x}" if backward else "повідомлень немає"
    used["обидва" if forward and backward else "один напрям" if forward or backward else "жодного"] += 1
    print(f"   {x} — {y}: {state}")
print(f"   асоціацій моделі {len(gc.DOM['assocs'])}: {dict(used)}")
dependencies = sorted((a, b) for a, b in pairs if not (gc.assoc(a, b) or gc.assoc(b, a)))
print(f"   залежностей без асоціації в моделі: {len(dependencies)}: " + ", ".join(f"{a} ⇢ {b}" for a, b in dependencies))
both = sorted({tuple(sorted(p)) for p in pairs if p[::-1] in pairs})
print(f"   пар із повідомленнями в обидва боки (puml_dcd малює лише одну стрілку): {len(both)} {both}")

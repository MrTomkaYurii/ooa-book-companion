"""Завдання 3.3-5. Автомат станів замовлення від LLM: матриця «стан × подія» проти лістингу 3.15.

  python solutions/ch03/3.3/llm_sm.py     — 3 прогони (кеш у runs/) і порівняння

Назви станів і подій задано в запиті, інакше матриці непорівнювані. Бізнес-правила описано природною мовою.
Еталон — order_states_exec_v2.puml. Порівнюються 30 клітинок і дії (ефекти переходів, entry, exit).
"""
import re
import sys
import tempfile
from pathlib import Path

ТУТ = Path(__file__).resolve().parent
КОРІНЬ = ТУТ.parents[2]
sys.path.insert(0, str(КОРІНЬ / "tools"))
sys.path.insert(0, str(ТУТ.parents[1] / "common"))
sys.path.insert(0, str(ТУТ / "frozen-uk"))  # FOR UKRAINIAN TEXT
sys.stdout.reconfigure(encoding="utf-8")
import sm_exec_uk as sm_exec  # noqa: E402
from conformance_uk import model_cell  # noqa: E402
from llm import ask, code_block  # noqa: E402

STATES = ["створено", "оплачено", "готується", "готово", "переданоКурʼєру"]
EVENTS = ["after(15 хв)", "курʼєрЗабрав", "платіжПідтверджено", "продавецьПрийняв", "підтвердитиДоставку", "скасувати"]
PROMPT = """Побудуй автомат станів UML замовлення платформи доставки їжі в PlantUML.
Стани (саме ці назви): створено, оплачено, готується, готово, переданоКурʼєру, доставлено, скасовано.
Події (саме ці назви): платіжПідтверджено, продавецьПрийняв, курʼєрЗабрав, підтвердитиДоставку, скасувати,
after(15 хв).
Бізнес-правила:
1. Нове замовлення має статус «створено»; товари резервуються.
2. Якщо оплату не підтверджено за 15 хвилин, замовлення скасовується.
3. Після підтвердження оплати продавця повідомляють; коли продавець прийняв замовлення, воно готується.
4. Клієнт може скасувати замовлення, доки його не передано курʼєру. Після оплати клієнту повертають кошти;
   якщо вже готували, продавцю компенсують витрати.
5. Коли приготування завершилося, замовлення стає готовим. Курʼєр може забрати лише готове замовлення.
6. Якщо курʼєр повідомив «забрав», поки замовлення ще готується, подію треба зберегти й обробити після готовності.
7. Після передавання курʼєру клієнта повідомляють; доставку підтверджують, і замовлення завершується.
8. Під час скасування резерв товарів знімається.
Синтаксис: переходи «A --> B : подія / дія»; перехід за завершенням приготування — без події;
дії стану — «state A : entry / дія» (також exit, do); відкладена подія — «state A : defer / подія».
Назви дій: зарезервуватиТовари, зняттяРезерву, повідомитиПродавця, повідомитиКлієнта, повернутиКошти,
компенсуватиПродавцю, приготування.
Відповідь — лише PlantUML в одному блоці ```, без пояснень."""


def normalize(text):
    """Коректний PlantUML, якого не розуміє спрощений розбір sm_exec: псевдоніми «state "назва" as id»
    і дії стану без слова state. Зміст моделі не змінюється."""
    alias = dict((a, n) for n, a in re.findall(r'^\s*state\s+"([^"]+)"\s+as\s+(\w+)', text, re.M))
    out = []
    for line in text.splitlines():
        if re.match(r'^\s*state\s+"[^"]+"\s+as\s+\w+\s*$', line):
            continue
        head, sep, label = line.partition(" : ") if "-->" in line else (line, "", "")
        for a, n in alias.items():
            head = re.sub(r"\b" + a + r"\b", n, head)
        line = head + sep + label
        m = re.match(r"^\s*(?!state\b)([^\s:>-]+)\s*:\s*(entry|exit|do|defer)\s*/(.*)$", line)
        if m:
            line = f"state {alias.get(m.group(1), m.group(1))} : {m.group(2)} / {m.group(3).strip()}"
        out.append(line)
    return chr(10).join(out) + chr(10), len(alias)


def actions(trans, behav):
    effects = {(t["src"], t["trigger"], t["effect"]) for t in trans if t["effect"] and t["src"] != "[*]"}
    state = {(s, k, v) for s, d in behav.items() for k, v in d.items() if k in ("entry", "exit", "do")}
    return effects, state


def cell(trans, behav, s, e):
    kind, target = model_cell(trans, behav, s, e)
    return {"перехід": target, "відкинуто": "—", "відкладено": "відкл."}[kind]


gold_t, gold_b = sm_exec.load(КОРІНЬ / "chapters/ch03/code/frozen-uk/order_states_exec_v2.puml")
gold = {(s, e): cell(gold_t, gold_b, s, e) for s in STATES for e in EVENTS}
for seed in (1, 2, 3):
    rec = ask(ТУТ, f"sm_s{seed}", PROMPT, seed=seed)
    f = Path(tempfile.mkdtemp()) / "sm.puml"
    text, aliases = normalize(code_block(rec["content"]))
    f.write_text(text, encoding="utf-8")
    trans, behav = sm_exec.load(f)
    got = {k: cell(trans, behav, *k) for k in gold}
    diffs = [k for k in gold if gold[k] != got[k]]
    print(f"== прогін {seed}: переходів {len(trans)}; псевдонімів розгорнуто {aliases}; клітинок, що збігаються: {len(gold) - len(diffs)} з {len(gold)}")
    for s, e in diffs:
        print(f"   {s} × {e}: еталон {gold[(s, e)]}, LLM {got[(s, e)]}")
    guards = [t for t in trans if t["guard"]]
    completion = [(t["src"], t["dst"]) for t in trans if t["trigger"] == "" and t["src"] != "[*]" and t["dst"] != "[*]"]
    print(f"   сторожових умов: {len(guards)}" + "".join(f" [{t['guard']}]" for t in guards)
          + f"; переходи за завершенням: {completion}")
    (ge, gs), (le, ls) = actions(gold_t, gold_b), actions(trans, behav)
    print(f"   ефекти переходів: еталон {len(ge)}, збіглося {len(ge & le)}; пропущено {sorted(ge - le)}; зайві {sorted(le - ge)}")
    print(f"   дії станів: еталон {len(gs)}, збіглося {len(gs & ls)}; пропущено {sorted(gs - ls)}; зайві {sorted(ls - gs)}")

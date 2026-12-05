"""Завдання 5.3-3. Два правила невдалого вручення: зміни моделей «Доставка», «Платежі» й мапи контекстів.

  python solutions/ch05/5.3/failed_delivery.py

Правило А «повторна спроба»: одна повторна спроба; після другої невдачі відправлення повертається
продавцю, клієнту повертають суму без вартості доставки.
Правило Б «негайне повернення»: після першої невдачі замовлення закривається, клієнту повертають усю суму,
доставку оплачує платформа.
Скрипт будує обидва варіанти від спільної бази, рахує змінені рядки й виконує сценарії на автоматах.
"""
import difflib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")
import sm_exec_uk as sm_exec  # noqa: E402
from context_cycles import analyse  # noqa: E402

BASE = {
    "delivery_states.puml": """@startuml delivery
[*] --> очікуєКурʼєра : відправленняСтворено
очікуєКурʼєра --> призначено : курʼєраПризначено
призначено --> вДорозі : забраноВПродавця
вДорозі --> доставлено : врученняПідтверджено / опублікувати ДоставкуЗавершено
вДорозі --> невдалаСпроба : спробаНевдала
доставлено --> [*]
@enduml
""",
    "payment_states.puml": """@startuml payment
[*] --> ініційовано : створити
ініційовано --> підтверджено : платіжПідтверджено
ініційовано --> відхилено : платіжВідхилено
підтверджено --> повернення : замовленняСкасовано / ініціюватиПовернення
повернення --> повернено : коштиПовернено
@enduml
""",
    "context_map.puml": (ROOT / "chapters/ch05/figures/fig5_8_context_map.puml").read_text(encoding="utf-8"),
    "events.md": """| Подія | Видавець | Споживачі | Дані |
| --- | --- | --- | --- |
| ЗамовленняОплачено | Замовлення | Доставка | номер, адреса, вікно |
| ДоставкуЗавершено | Доставка | Замовлення | номер, час |
""",
}


def sub(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


A = dict(BASE)
A["delivery_states.puml"] = sub(BASE["delivery_states.puml"], "доставлено --> [*]\n",
    "невдалаСпроба --> вДорозі : повторитиСпробу\n"
    "невдалаСпроба --> повертаєтьсяПродавцю : другаСпробаНевдала\n"
    "повертаєтьсяПродавцю --> повернутоПродавцю : продавецьПрийнявПовернення / опублікувати ДоставкуНеВиконано\n"
    "повернутоПродавцю --> [*]\nдоставлено --> [*]\n")
A["payment_states.puml"] = sub(BASE["payment_states.puml"], "повернення --> повернено",
    "підтверджено --> частковеПовернення : доставкуНеВиконано / повернутиБезВартостіДоставки\n"
    "частковеПовернення --> повернено : коштиПовернено\nповернення --> повернено")
A["context_map.puml"] = sub(BASE["context_map.puml"], "@enduml",
    'ORD ..> DEL : "D ← U [PL]: подія ДоставкуНеВиконано"\nPAY ..> DEL : "D [ACL] ← U [PL]: подія ДоставкуНеВиконано"\n@enduml')
A["events.md"] = BASE["events.md"] + ("| СпробаВрученняНевдала | Доставка | Клієнти (сповіщення) | номер, причина, № спроби |\n"
    "| ДоставкуНеВиконано | Доставка | Замовлення, Платежі | номер, причина, вартість доставки |\n")

B = dict(BASE)
B["delivery_states.puml"] = sub(BASE["delivery_states.puml"], "вДорозі --> невдалаСпроба : спробаНевдала\n",
    "вДорозі --> невдалаСпроба : спробаНевдала / опублікувати ДоставкуНеВиконано\nневдалаСпроба --> [*]\n")
B["payment_states.puml"] = sub(BASE["payment_states.puml"], "повернення --> повернено",
    "підтверджено --> повернення : доставкуНеВиконано / ініціюватиПовернення\nповернення --> повернено")
B["context_map.puml"] = A["context_map.puml"]
B["events.md"] = BASE["events.md"] + "| ДоставкуНеВиконано | Доставка | Замовлення, Платежі | номер, причина |\n"

SCENARIOS = {
    "А": [("delivery_states.puml", "друга спроба вдала",
           ["курʼєраПризначено", "забраноВПродавця", "спробаНевдала", "повторитиСпробу", "врученняПідтверджено"]),
          ("delivery_states.puml", "дві невдачі",
           ["курʼєраПризначено", "забраноВПродавця", "спробаНевдала", "другаСпробаНевдала", "продавецьПрийнявПовернення"]),
          ("payment_states.puml", "часткове повернення", ["платіжПідтверджено", "доставкуНеВиконано", "коштиПовернено"])],
    "Б": [("delivery_states.puml", "одна невдача", ["курʼєраПризначено", "забраноВПродавця", "спробаНевдала"]),
          ("payment_states.puml", "повне повернення", ["платіжПідтверджено", "доставкуНеВиконано", "коштиПовернено"])],
}

for key, files in (("А", A), ("Б", B)):
    d = HERE / ("rule_a" if key == "А" else "rule_b")
    d.mkdir(exist_ok=True)
    print(f"===== Правило {key}")
    total = {}
    for name, text in files.items():
        (d / name).write_text(text, encoding="utf-8", newline="\n")
        lines = [l for l in difflib.unified_diff(BASE[name].splitlines(), text.splitlines(), lineterm="", n=0)
                 if l[:1] in "+-" and not l.startswith(("+++", "---"))]
        total[name] = len(lines)
    print("   змінених рядків: " + ", ".join(f"{k} {v}" for k, v in total.items()) + f"; разом {sum(total.values())}")
    for model, title, events in SCENARIOS[key]:
        trans, behav = sm_exec.load(d / model)
        log = []
        m = sm_exec.Machine(trans, behav, lambda _t, s: log.append(s))
        m.run([(i, e) for i, e in enumerate(events, 1)])
        final = (m.timeline[-2][1] + " → кінець") if m.done else m.state
        dropped = sum("ВІДКИНУТО" in x for x in log)
        print(f"   {title:<22} → {final}; відкинутих подій {dropped}")
    analyse(d / "context_map.puml")

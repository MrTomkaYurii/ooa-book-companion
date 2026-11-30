"""Завдання 3.4-5. Діаграма контейнерів C4 у PlantUML від LLM: синтаксис і структурна перевірка.

  python solutions/ch03/3.4/llm_c4.py     — 3 прогони (кеш у runs/)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ТУТ = Path(__file__).resolve().parent
КОРІНЬ = ТУТ.parents[2]
sys.path.insert(0, str(КОРІНЬ / "tools"))
sys.path.insert(0, str(ТУТ.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from ad_check import c4_elements  # noqa: E402
from llm import ask, code_block  # noqa: E402

JAR = Path(os.environ.get("OOA_TOOLCHAINS", КОРІНЬ.parent / "tools" / "vendor")) / "plantuml.jar"
PROMPT = """Побудуй діаграму контейнерів моделі C4 в PlantUML (бібліотека <C4/C4_Container>) для платформи
замовлення та доставки їжі.
Опис: клієнти користуються мобільним застосунком, продавці — вебкабінетом, курʼєри — своїм мобільним застосунком.
Усі застосунки звертаються до платформи через API-шлюз. Платформа складається з сервісів за обмеженими
контекстами «Клієнти», «Каталог», «Замовлення», «Платежі», «Доставка» (назви контейнерів — «Сервіс «Назва»»).
Сервіс замовлень отримує ціни з каталогу й ініціює оплату в платежах. Платежі працюють із зовнішнім платіжним
провайдером. Платежі повідомляють замовленням про підтвердження оплати (подія ПлатіжПідтверджено), замовлення
повідомляють доставку (подія ЗамовленняОплачено), доставка — замовлення (подія ДоставкуЗавершено); події
передаються через брокер подій. Кожен сервіс має власну схему даних у реляційній СКБД.
Відповідь — лише PlantUML в одному блоці ```, без пояснень."""
SERVICES = ["Клієнти", "Каталог", "Замовлення", "Платежі", "Доставка"]
EVENTS = [("ПлатіжПідтверджено", "Платежі", "Замовлення"), ("ЗамовленняОплачено", "Замовлення", "Доставка"),
          ("ДоставкуЗавершено", "Доставка", "Замовлення")]

import re  # noqa: E402
REL = re.compile(r'^\s*(?:Rel\w*|BiRel\w*)\(\s*(\w+)\s*,\s*(\w+)\s*(?:,\s*"([^"]*)")?')

for seed in (1, 2, 3):
    rec = ask(ТУТ, f"c4_s{seed}", PROMPT, seed=seed)
    f = Path(tempfile.mkdtemp()) / "c4.puml"
    f.write_text(code_block(rec["content"]), encoding="utf-8")
    r = subprocess.run(["java", "-Djava.awt.headless=true", "-jar", str(JAR), "-charset", "UTF-8", "-checkonly", str(f)],
                       capture_output=True)
    r2 = subprocess.run(["java", "-Djava.awt.headless=true", "-jar", str(JAR), "-charset", "UTF-8", "-tsvg", str(f)],
                        capture_output=True)
    ok = r.returncode == 0 and r2.returncode == 0
    print(f"== прогін {seed}: синтаксис і рендеринг PlantUML — {'так' if ok else 'НІ'}")
    if not ok:
        print("   " + (r.stderr + r2.stderr).decode("utf-8", "replace").strip().replace(str(f), "c4.puml")[:300])
    els, rels = c4_elements(f)
    labels = [m.groups() for m in map(REL.match, f.read_text(encoding="utf-8").splitlines()) if m]
    dangling = [(a, b) for a, b, _l in labels if a not in els or b not in els]
    names = {e["name"] for e in els.values()}
    ids = {e["name"]: k for k, e in els.items()}
    missing = [s for s in SERVICES if f"Сервіс «{s}»" not in names]
    brokers = [e["name"] for e in els.values() if "Queue" in e["kind"] or "брокер" in e["name"].lower()]
    dbs = [e["name"] for e in els.values() if "Db" in e["kind"]]
    print(f"   елементів {len(els)}, звʼязків {len(labels)}, звʼязків з невідомими елементами {len(dangling)}"
          + (f": {dangling[:4]}" if dangling else ""))
    print(f"   сервісів без контейнера за шаблоном назви: {', '.join(missing) or 'немає'}; "
          f"брокерів {len(brokers)}; баз даних {len(dbs)}")
    broker = ids.get(brokers[0]) if brokers else None
    for event, publisher, subscriber in EVENTS:
        p, s = ids.get(f"Сервіс «{publisher}»"), ids.get(f"Сервіс «{subscriber}»")
        pub = any(a == p and b == broker and event in (lab or "") for a, b, lab in labels)
        sub = any(a == broker and b == s and event in (lab or "") for a, b, lab in labels)
        direct = any(a == p and b == s and event in (lab or "") for a, b, lab in labels)
        print(f"   {event}: видавець→брокер {'так' if pub else 'ні'}, брокер→підписник {'так' if sub else 'ні'}"
              + (", є прямий звʼязок повз брокер" if direct else ""))

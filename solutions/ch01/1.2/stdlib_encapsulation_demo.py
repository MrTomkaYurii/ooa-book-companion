"""Завдання 1.2-2. Три порушення інкапсуляції у відкритому проєкті — стандартній бібліотеці CPython.

Кожен приклад відтворює наслідок порушення, а не лише показує код.
"""
import email.message
import logging
import sys
import xml.dom.minidom as minidom

sys.stdout.reconfigure(encoding="utf-8")
print("Python", sys.version.split()[0])

# 1. П2 «витік колекції»: get_payload() повертає посилання на внутрішній список частин листа.
лист = email.message.EmailMessage()
лист.set_content("текст")
лист.add_attachment(b"x", maintype="application", subtype="octet-stream", filename="x.bin")
частини = лист.get_payload()
було = len(частини)
частини.clear()                                        # зміна «копії» змінює сам лист
print(f"1) email: частин у листі було {було}; після clear() повернутого списку — {len(лист.get_payload())}")

# 2. П2 відкрита змінна колекція: Logger.handlers — публічний список; addHandler() охороняє
#    «без дублікатів» під блокуванням, а пряма зміна списку обходить і перевірку, і блокування.
журнал = logging.getLogger("demo")
обробник = logging.NullHandler()
журнал.addHandler(обробник)
журнал.addHandler(обробник)
після_add = журнал.handlers.count(обробник)
журнал.handlers.append(обробник)
print(f"2) logging: після двох addHandler() — {після_add} обробник; після handlers.append() — "
      f"{журнал.handlers.count(обробник)} однакові (кожен запис буде оброблено двічі)")

# 3. П2 з порушенням інваріанта дерева: childNodes — внутрішній список; appendChild() підтримує
#    parentNode і зв'язки сусідів, а childNodes.append() — ні.
док = minidom.parseString("<a><b/></a>")
корінь = док.documentElement
вузол = док.createElement("c")
корінь.childNodes.append(вузол)
print(f"3) minidom: після childNodes.append(c): c.parentNode={вузол.parentNode}, "
      f"b.nextSibling={корінь.firstChild.nextSibling} — інваріант дерева порушено")

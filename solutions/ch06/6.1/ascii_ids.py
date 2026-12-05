"""Exercise 6.1-4. A copy of the BPMN with Latin identifiers.

FOR UKRAINIAN TEXT: the exercise was run on the Ukrainian artefacts, so inputs and output stay Ukrainian.

Завдання 6.1-4. Копія BPMN з латинськими ідентифікаторами (назви елементів не змінюються).

  python solutions/ch06/6.1/ascii_ids.py <вхід.bpmn> <вихід.bpmn>

Змінюються лише значення id, посилання на них (…Ref) та вміст flowNodeRef. Посилання, для яких немає
елемента з таким id (messageRef на назву сигналу, dataObjectRef на неоголошений обʼєкт), лишаються
посиланнями «в нікуди» — їх покаже перевірка.
"""
import re
import sys
from pathlib import Path

TABLE = dict(zip("абвгґдеєжзиіїйклмнопрстуфхцчшщьюяʼ",
                 ["a", "b", "v", "h", "g", "d", "e", "ie", "zh", "z", "y", "i", "i", "i", "k", "l", "m", "n", "o", "p",
                  "r", "s", "t", "u", "f", "kh", "ts", "ch", "sh", "shch", "", "iu", "ia", ""]))


def ascii_id(value):
    out = "".join(TABLE.get(c.lower(), c) if not c.isascii() else c for c in value)
    return re.sub(r"[^A-Za-z0-9_.-]", "_", out)


text = Path(sys.argv[1]).read_text(encoding="utf-8")
ids = {}
for value in re.findall(r'\sid="([^"]+)"', text):
    new = ascii_id(value)
    while new in ids.values():
        new += "_"
    ids[value] = new
text = re.sub(r'(\s(?:id|\w+Ref)=")([^"]+)(")', lambda m: m.group(1) + ids.get(m.group(2), ascii_id(m.group(2))) + m.group(3), text)
text = re.sub(r"(<flowNodeRef>)([^<]+)(</flowNodeRef>)", lambda m: m.group(1) + ids.get(m.group(2), ascii_id(m.group(2))) + m.group(3), text)
Path(sys.argv[2]).write_text(text, encoding="utf-8", newline="\n")
print(f"ідентифікаторів перетворено: {sum(k != v for k, v in ids.items())} з {len(ids)}")

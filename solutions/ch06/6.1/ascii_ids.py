"""Exercise 6.1-4. A copy of a BPMN file with Latin identifiers (element names are not changed).

  python solutions/ch06/6.1/ascii_ids.py <input.bpmn> <output.bpmn>

Only the values of id, references to them (…Ref) and the content of flowNodeRef are changed. References for which there
is no element with such an id stay dangling — the check shows them. The transliteration table is for Cyrillic
identifiers, which the Ukrainian export contains; the English export needs only the replacement of other characters.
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
print(f"identifiers converted: {sum(k != v for k, v in ids.items())} of {len(ids)}")

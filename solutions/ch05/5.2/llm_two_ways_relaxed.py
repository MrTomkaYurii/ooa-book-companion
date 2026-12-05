"""Exercise 5.2-4. A second, lenient evaluation of the same answers.

FOR UKRAINIAN TEXT: the experiment was run for a Ukrainian description, so the inputs, matching rules and output stay Ukrainian.

Завдання 5.2-4, друга оцінка тих самих відповідей: синтаксис і поблажливе зіставлення.

  python solutions/ch05/5.2/llm_two_ways_relaxed.py

Поблажливо: назви з пробілами чи дефісом зливаються в одне слово («Позиція замовлення» → ПозиціяЗамовлення),
а слова опису зводяться до термінів еталона: Ресторан(-партнер) → Продавець, Страва → Товар,
Позиція → ПозиціяЗамовлення. Атрибути порівнюються без пробілів і регістру.
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")
from llm_two_ways import GOLD, elements, prf  # noqa: E402

JAR = Path(os.environ.get("OOA_TOOLCHAINS", ROOT.parent / "tools" / "vendor")) / "plantuml.jar"
RENAME = {"ресторанпартнер": "продавець", "ресторан": "продавець", "страва": "товар", "позиція": "позиціязамовлення"}


def canon(name):
    key = re.sub(r"[\s\-'ʼ’]", "", name).lower()
    return RENAME.get(key, key)


def normalised(path):
    text = path.read_text(encoding="utf-8")
    names = [m.strip() for m in re.findall(r'^\s*(?:class|enum)\s+"?([^"{<\n]+?)"?\s*(?:<<[^>]*>>\s*)?\{', text, re.M)]
    for name in sorted(names, key=len, reverse=True):
        text = re.sub(r'"?(?<![\wʼ\'])' + re.escape(name) + r'(?![\wʼ\'])"?(?=\s*(?:\{|<<|"|--|\*--|:|$))',
                      canon(name), text, flags=re.M)
    lines = []
    for line in text.splitlines():
        a = re.match(r"^(\s+)[+\-#~]?\s*([^:(){}<>\"]+?)\s*:\s*(.+)$", line)
        if a and "--" not in line:
            line = f"{a.group(1)}{re.sub(r'[^\wʼ]', '', a.group(2)).lower()} : {a.group(3)}"
        lines.append(line)
    out = Path(tempfile.mkdtemp()) / path.name
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def renders(path):
    return subprocess.run(["java", "-Djava.awt.headless=true", "-jar", str(JAR), "-charset", "UTF-8", "-checkonly",
                           str(path)], capture_output=True).returncode == 0


def fold(parts):
    cls, attrs, links = parts
    return ({canon(c) for c in cls}, {(canon(c), re.sub(r"[\s_]", "", a)) for c, a in attrs},
            {frozenset(canon(x) for x in link) for link in links})


gold = fold(elements(GOLD))
print(f"{'прогін':<13}{'PlantUML':<10}" + "".join(f"{k + ' P/R/F1':<22}" for k in ("класи", "атрибути", "асоціації")))
for title, prefix in (("одним", "single"), ("поетапно", "staged")):
    sums = [0, 0, 0]
    for seed in (1, 2, 3):
        path = HERE / "runs" / f"{prefix}_s{seed}.puml"
        cells = [prf(f, g) for f, g in zip(fold(elements(normalised(path))), gold)]
        sums = [s + c[2] for s, c in zip(sums, cells)]
        print(f"{title + ' ' + str(seed):<13}{'так' if renders(path) else 'НІ':<10}"
              + "".join(f"{f'{p:.2f}/{r:.2f}/{f:.2f}':<22}" for p, r, f in cells))
    print(f"{title} середнє F1: " + "; ".join(f"{s / 3:.2f}" for s in sums))

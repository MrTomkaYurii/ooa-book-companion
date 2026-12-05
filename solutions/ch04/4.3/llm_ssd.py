"""Завдання 4.3-5. Діаграма послідовності системного рівня для UC2 від LLM і порівняння з розширеннями.

  python solutions/ch04/4.3/llm_ssd.py     — 3 прогони (кеш у runs/)

Машинно перевіряється: синтаксис PlantUML, учасники (на системному рівні — лише актори і «Система»), фрагменти
alt/opt/loop/break і їхні умови, ознаки двох розширень (3а — відмова провайдера й повернення до кроку 1;
*а — 15 хв без підтвердження → скасування). Ознаки розширень шукаються за ключовими словами, тому кожну
діаграму переглянуто й вручну (висновки — у 4.3.md).
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from llm import ask, code_block  # noqa: E402

JAR = Path(os.environ.get("OOA_TOOLCHAINS", ROOT.parent / "tools" / "vendor")) / "plantuml.jar"
spec = (ROOT / "chapters/ch04/code/p43-uk/uc_specs_v2.md").read_text(encoding="utf-8")
uc2 = "# UC2" + spec.split("# UC2", 1)[1].split("\n# UC3", 1)[0]
PROMPT = """Побудуй діаграму послідовності системного рівня (SSD) в PlantUML за специфікацією прецедента.
На системному рівні система — «чорна скринька»: учасники лише актори прецедента і зовнішні системи та один
учасник «Система». Покажи основний сценарій і всі розширення фрагментами alt, opt, loop або break.
Відповідь — лише PlantUML в одному блоці ```.

""" + uc2

for seed in (1, 2, 3):
    rec = ask(HERE, f"ssd_s{seed}", PROMPT, seed=seed)
    text = code_block(rec["content"])
    f = Path(tempfile.mkdtemp()) / "ssd.puml"
    f.write_text(text, encoding="utf-8")
    r = subprocess.run(["java", "-Djava.awt.headless=true", "-jar", str(JAR), "-charset", "UTF-8", "-tsvg", str(f)],
                       capture_output=True)
    declared = re.findall(r'^\s*(?:actor|participant|boundary|control|entity|database)\s+(?:"([^"]+)"|(\S+))', text, re.M)
    names = [a or b for a, b in declared]
    frags = re.findall(r"^\s*(alt|opt|loop|break|else|par)\b(.*)$", text, re.M)
    low = text.lower()
    ext3 = bool(re.search(r"відхил|відмов", low))
    back = any(k == "loop" for k, _ in frags)
    timeout = bool(re.search(r"15\s*хв", low))
    cancel = bool(re.search(r"скасов|скасову", low))
    print(f"== прогін {seed}: рендеринг {'так' if r.returncode == 0 else 'НІ'}")
    print(f"   учасники: {'; '.join(names) or 'не оголошені явно'}")
    print("   фрагменти: " + ("; ".join(f"{k}{c.rstrip()}" for k, c in frags) or "немає"))
    print(f"   3а (відмова провайдера): згадано {'так' if ext3 else 'ні'}; повернення до кроку 1 як loop: {'так' if back else 'ні'}")
    print(f"   *а (15 хв): час згадано {'так' if timeout else 'ні'}; скасування {'так' if cancel else 'ні'}")
    print(text)

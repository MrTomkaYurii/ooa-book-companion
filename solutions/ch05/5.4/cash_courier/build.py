"""Завдання 5.4-2. Три варіанти ремонту «який курʼєр отримав готівку?» і їх порівняння model_evolution diff."""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.stdout.reconfigure(encoding="utf-8")
base = (ROOT / "chapters/ch05/code/p54-uk/domain_v4.puml").read_text(encoding="utf-8")


def sub(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


variants = {
    "В1_асоціація": sub(base, "Доставка \"0..*\" -- \"0..1\" Курʼєр : виконується >\n",
                        "Доставка \"0..*\" -- \"0..1\" Курʼєр : виконується >\n"
                        "Платіж \"0..*\" -- \"0..1\" Курʼєр : отриманий готівкою >\n"),
    "В2_атрибут": sub(sub(base, "  час : ДатаЧас\n}\nclass Доставка", "  час : ДатаЧас\n  отримувачГотівки : "
                          "ІдентифікаторКурʼєра [0..1]\n}\nclass Доставка"),
                      "class КодЗамовлення <<dataType>> {",
                      "class ІдентифікаторКурʼєра <<dataType>> {\n  значення : String\n}\nclass КодЗамовлення <<dataType>> {"),
    "В3_обчислення": sub(base, "  час : ДатаЧас\n}\nclass Доставка",
                         "  час : ДатаЧас\n  /отримувачГотівки : String [0..1]\n}\nclass Доставка"),
}
for name, text in variants.items():
    f = HERE / f"{name}.puml"
    f.write_text(text, encoding="utf-8", newline="\n")
    print(f"===== {name}")
    for tool, args in (("model_evolution_uk.py", ["diff", ROOT / "chapters/ch05/code/p54-uk/domain_v4.puml", f]),
                       ("check_domain_model.py", [f])):
        r = subprocess.run([sys.executable, str(ROOT / "tools" / tool), *map(str, args)], capture_output=True,
                           encoding="utf-8")
        lines = r.stdout.rstrip().splitlines()
        print("\n".join(lines[1:] if tool == "model_evolution_uk.py" else lines[-1:]))

"""FOR UKRAINIAN TEXT: recorded experiment on the Ukrainian model, prompts and answers.

Завдання 9.1-6. Правило А6 «клас не може бути частиною двох композицій» на відповідях конвеєра книги."""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "chapters/ch09/code/p91-uk"))
import check_domain_model as C  # noqa: E402
import pipeline_demo as P  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")


def a6(assocs, strict_only=True):
    """Класи, що є частиною двох і більше композицій. Ромб `*` стоїть з боку цілого."""
    wholes = {}
    for left, lm, arrow, rm, right, _ in assocs:
        if arrow.startswith("*"):
            wholes.setdefault(right, []).append((left, lm))
        elif arrow.endswith("*"):
            wholes.setdefault(left, []).append((right, rm))
    return {part: w for part, w in wholes.items() if len(w) > 1}


def run(name, code):
    p = Path(tempfile.mkdtemp()) / "m.puml"
    p.write_text(P.DOMAIN.replace("Товар -[hidden]", code + "\nТовар -[hidden]"), encoding="utf-8")
    _, assocs, problems = C.check(str(p))
    found = a6(assocs)
    text = "; ".join(f"{part} ← " + ", ".join(f"{w} «{m}»" for w, m in ws) for part, ws in found.items())
    print(f"{name:14} А1–А5: {len(problems)}; А6: {len(found)}  {text}")
    return len(found)


run("модель v6", "")
total = 0
for f in sorted(P.RUNS.glob("*.json")):
    d = json.loads(f.read_text(encoding="utf-8"))
    if d["job"] in ("О", "Пс-1") and P.blocks(d["answer"]):
        total += run(f.stem, P.blocks(d["answer"])[0])
print("Усього порушень А6 у відповідях:", total)

print("\nКонтрольний приклад (навмисне порушення):")
run("мутант", 'class Промокод\nЗамовлення "1" *-- "0..*" Промокод : має >\nПродавець "1" *-- "0..*" Промокод : видає >')

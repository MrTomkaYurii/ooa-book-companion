"""Завдання 4.2-5. Діаграма прецедентів від LLM за вимогами ВЗС і СВ; перевірка обома інструментами.

  python solutions/ch04/4.2/llm_uc.py     — 3 прогони (кеш у runs/)
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE.parents[1] / "common"))
sys.stdout.reconfigure(encoding="utf-8")
from javarun import run  # noqa: E402
from llm import ask, code_block  # noqa: E402
from uc_check_uk import parse  # noqa: E402

REQ = ROOT / "chapters/ch04/code/p42-uk/requirements_v3.json"
spec = json.loads(REQ.read_text(encoding="utf-8"))
needs = "\n".join(f"{r['id']}: {r['текст']}" for r in spec["вимоги_зацікавлених_сторін"])
system = "\n".join(f"{r['id']}: {r['текст']}" for r in spec["системні_вимоги"])
PROMPT = f"""Побудуй діаграму прецедентів UML платформи замовлення та доставки їжі за вимогами.
Нотація PlantUML (дотримуйся точно):
actor "Назва" as Ідентифікатор
rectangle "Платформа доставки" {{
  usecase "UC1 Дієслово обʼєкт" as UC1
  usecase "UC5 Назва\\n--\\nточки розширення:\\nназва точки" as UC5
}}
Ідентифікатор -- UC1
UC7 ..> UC3 : <<include>>
UC13 ..> UC5 : <<extend>>\\n[умова]
Відповідь — лише PlantUML в одному блоці ```.

Вимоги зацікавлених сторін:
{needs}

Системні вимоги:
{system}"""

gold = parse([ROOT / "chapters/ch04/code/p42-uk" / f for f in ("uc_v2_client.puml", "uc_v2_seller_courier.puml")])
GOLD_ACTORS = sorted(set(gold["actors"].values()))


def norm(s):
    return re.sub(r"[^а-яіїєґa-z]", "", s.lower())


print("Актори книжкової моделі: " + "; ".join(GOLD_ACTORS))
for seed in (1, 2, 3):
    rec = ask(HERE, f"uc_s{seed}", PROMPT, seed=seed)
    f = Path(tempfile.mkdtemp()) / "uc.puml"
    f.write_text(code_block(rec["content"]), encoding="utf-8")
    model = parse([f])
    actors = list(model["actors"].values())
    found = [g for g in GOLD_ACTORS if norm(g) in {norm(a) for a in actors}]
    extra = [a for a in actors if norm(a) not in {norm(g) for g in GOLD_ACTORS}]
    print(f"\n== прогін {seed}: акторів {len(actors)}, прецедентів {len(model['cases'])}, асоціацій {len(model['assoc'])}, "
          f"include {len(model['incl'])}, extend {len(model['ext'])}")
    print(f"   актори: {'; '.join(actors)}")
    print(f"   з книжкових знайдено {len(found)} з {len(GOLD_ACTORS)}; пропущено: "
          + ("; ".join(g for g in GOLD_ACTORS if g not in found) or "немає") + "; інші: " + ("; ".join(extra) or "немає"))
    code, out, err = run([ROOT / "chapters/ch04/code/p42-uk/UseCaseModel.java"], [f.with_suffix(".uml"), f])
    lines = out.splitlines() if not code else (err.splitlines()[:3] or ["помилка запуску"])
    print("   " + "\n   ".join(x for x in lines if not x.startswith(("XMI", "Модель", "Акторів"))))
    r = subprocess.run([sys.executable, str(ROOT / "tools/uc_check_uk.py"), str(REQ), str(f)], capture_output=True,
                       encoding="utf-8")
    summary = [x for x in r.stdout.splitlines() if x.startswith(("[НІ", "Підсумок"))]
    print("   uc_check: " + ("; ".join(summary) if summary else r.stderr.strip().splitlines()[-1]))
    for x in r.stdout.splitlines():
        if x.startswith("      ") and "посилаються" not in x:
            print("   " + x.strip()[:150])

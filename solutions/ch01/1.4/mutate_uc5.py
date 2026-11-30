"""Завдання 1.4-3. Мутаційна перевірка тестів: кожен мутант вилучає реалізацію одного пункту контракту."""
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ТУТ = Path(__file__).resolve().parent
МУТАНТИ = {
    "Р2 без перевірки власника": ("if з.клієнт_ід != клієнт_ід:", "if False:"),
    "Р3 дозволено повторне скасування": ("(СтатусЗамовлення.СТВОРЕНО, СтатусЗамовлення.ОПЛАЧЕНО)",
                                         "(СтатусЗамовлення.СТВОРЕНО, СтатусЗамовлення.ОПЛАЧЕНО, СтатусЗамовлення.СКАСОВАНО)"),
    "Р4 без перевірки причини": ("if not причина.strip():", "if False:"),
    "П1 причину не збережено": ("self._причина_скасування = причина", "pass"),
    "П3 бонуси не нараховано": ("клієнт.нарахувати_бонуси(self.бонуси)", "pass"),
    "П4 курʼєра не відвʼязано": ("self._курʼєр_ід = None                                                            # П4", "pass"),
    "Атомарність: зміни до перевірки Р4": (
        "        if not причина.strip():                                                           # Р4\n"
        "            raise ПорушенняПередумови(\"причина скасування обовʼязкова\")\n",
        ""),
}
код = (ТУТ / "uc5.py").read_text(encoding="utf-8")
вбито = 0
for назва, (було, стало) in МУТАНТИ.items():
    assert було in код, назва
    тека = Path(tempfile.mkdtemp())
    (тека / "uc5.py").write_text(код.replace(було, стало, 1), encoding="utf-8")
    (тека / "test_uc5.py").write_text((ТУТ / "test_uc5.py").read_text(encoding="utf-8"), encoding="utf-8")
    r = subprocess.run([sys.executable, str(тека / "test_uc5.py")], capture_output=True, text=True, encoding="utf-8")
    вбитий = r.returncode != 0
    вбито += вбитий
    падіння = [р.split(" (")[0] for р in r.stderr.splitlines() if р.startswith(("FAIL:", "ERROR:"))]
    print(f"{'вбито   ' if вбитий else 'ВИЖИВ   '} {назва:<38} {', '.join(п.split()[-1] for п in падіння)}")
print(f"\nВбито мутантів: {вбито}/{len(МУТАНТИ)}")

"""Завдання 1.3-2. Сувора статична перевірка реалізацій TypeScript і Python, у тому числі з варіантом А завдання 1
(новий спосіб оплати без гілки в `опис`), щоб побачити, чи вкаже аналізатор на неповний розбір.

  python solutions/ch01/1.3/strict_check.py

Потрібні (не входять до стандартної бібліотеки):  npm i -D typescript   і   python -m pip install mypy
Якщо засобу немає, скрипт повідомляє про це й не вважає перевірку пройденою.
"""
import importlib.util
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ТУТ = Path(__file__).resolve().parent
КОРІНЬ = ТУТ.parents[2]
P13 = КОРІНЬ / "chapters/ch01/code/p13"

spec = importlib.util.spec_from_file_location("installment", ТУТ / "installment.py")
inst = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inst)


def засіб(мова):
    if мова == "TypeScript":
        tsc = shutil.which("tsc") or (КОРІНЬ / "node_modules/.bin/tsc.cmd")
        return [str(tsc), "--strict", "--noEmit", "--target", "es2022", "--lib", "es2022,dom"] if Path(str(tsc)).exists() or shutil.which("tsc") else None
    if importlib.util.find_spec("mypy"):
        return [sys.executable, "-m", "mypy", "--strict", "--python-version", "3.12"]
    if shutil.which("pyright"):
        return ["pyright"]
    return None


def перевірити(мова, варіант):
    файл, _, правки_а, правка_б = inst.ПРАВКИ[мова]
    команда = засіб(мова)
    if not команда:
        return "НЕ ПЕРЕВІРЕНО: засіб не встановлено"
    тека = Path(tempfile.mkdtemp(prefix="strict_"))
    текст = (P13 / файл).read_text(encoding="utf-8")
    if варіант != "вихідний":
        текст = inst.застосувати(текст, правки_а + ([правка_б] if варіант == "Б" else []))
    (тека / файл).write_text(текст, encoding="utf-8")
    r = subprocess.run(команда + [str(тека / файл)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    shutil.rmtree(тека, ignore_errors=True)
    вихід = (r.stdout + r.stderr).strip().replace(str(тека), "")
    return f"код {r.returncode}\n      " + "\n      ".join(вихід.splitlines()[:12])


if __name__ == "__main__":
    for мова in ("TypeScript", "Python"):
        for варіант in ("вихідний", "А", "Б"):
            print(f"{мова:<11} {варіант:<9}: {перевірити(мова, варіант)}")

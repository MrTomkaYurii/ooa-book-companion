"""Завдання 2.3-4. Перевірка драйвера merge_puml.py у справжньому git на трьох сценаріях.

  python solutions/ch02/2.3/merge_demo.py

Для кожного сценарію створюється тимчасовий репозиторій: спершу злиття БЕЗ драйвера (стандартний git),
потім те саме з драйвером, зареєстрованим через .gitattributes і git config.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ТУТ = Path(__file__).resolve().parent
КОРІНЬ = ТУТ.parents[2]
DRIVER = (ТУТ / "merge_puml.py").as_posix()

БАЗА = """@startuml domain
hide circle
class Продавець {
  назва : String
  адреса : Адреса
}
class Товар {
  назва : String
  ціна : Гроші
}
Продавець "1" *-- "0..*" Товар : пропонує >
@enduml
"""

СЦЕНАРІЇ = {
    "1. Лістинг 2.14: різні атрибути в тому самому класі": (
        [("  адреса : Адреса\n", "  адреса : Адреса\n  мінімальнаСума : Гроші\n")],
        [("  адреса : Адреса\n", "  адреса : Адреса\n  рейтинг : Real [0..1]\n")]),
    "2. Справжня суперечність: той самий атрибут, різні типи": (
        [("  адреса : Адреса\n", "  адреса : Адреса\n  рейтинг : Integer\n")],
        [("  адреса : Адреса\n", "  адреса : Адреса\n  рейтинг : Real [0..1]\n")]),
    "3. Різні класи + нова асоціація в одній гілці": (
        [("  ціна : Гроші\n", "  ціна : Гроші\n  опис : String [0..1]\n")],
        [("  адреса : Адреса\n", "  адреса : Адреса\n  телефон : String\n"),
         ("@enduml", "class Категорія {\n  назва : String\n}\nТовар \"0..*\" -- \"1\" Категорія : належить >\n@enduml")]),
}


def git(d, *a, check=True):
    return subprocess.run(["git", "-C", str(d), "-c", "user.name=demo", "-c", "user.email=demo@example.invalid", *a],
                          capture_output=True, text=True, encoding="utf-8", check=check)


def застосувати(text, правки):
    for a, b in правки:
        assert a in text, a
        text = text.replace(a, b, 1)
    return text


def прогін(назва, наша, їхня, з_драйвером):
    d = Path(tempfile.mkdtemp(prefix="merge_"))
    git(d, "init", "-q", "-b", "main")
    if з_драйвером:
        (d / ".gitattributes").write_text("*.puml merge=puml\n", encoding="utf-8")
        git(d, "config", "merge.puml.name", "семантичне злиття PlantUML")
        git(d, "config", "merge.puml.driver", f'"{sys.executable}" "{DRIVER}" %O %A %B')
    f = d / "domain.puml"
    f.write_text(БАЗА, encoding="utf-8")
    git(d, "add", "-A")
    git(d, "commit", "-qm", "база")
    git(d, "checkout", "-qb", "feature")
    f.write_text(застосувати(БАЗА, їхня), encoding="utf-8")
    git(d, "commit", "-qam", "feature")
    git(d, "checkout", "-q", "main")
    f.write_text(застосувати(БАЗА, наша), encoding="utf-8")
    git(d, "commit", "-qam", "main")
    r = git(d, "merge", "feature", "-m", "merge", check=False)
    результат = f.read_text(encoding="utf-8")
    ok = r.returncode == 0
    zminy = ""
    if ok:
        base = d / "base.puml"
        base.write_text(БАЗА, encoding="utf-8")
        m = subprocess.run([sys.executable, str(КОРІНЬ / "tools/model_diff.py"), str(base), str(f)],
                           capture_output=True, text=True, encoding="utf-8")
        zminy = "\n".join("      " + x.strip() for x in m.stdout.splitlines()[1:])
    shutil.rmtree(d, ignore_errors=True)
    return ok, результат, zminy


for назва, (наша, їхня) in СЦЕНАРІЇ.items():
    print(f"=== {назва}")
    for драйвер in (False, True):
        ok, текст, зміни = прогін(назва, наша, їхня, драйвер)
        print(f"  {'з драйвером ' if драйвер else 'стандартний git'}: {'злито' if ok else 'КОНФЛІКТ'}")
        if драйвер:
            print("    результат:\n" + "\n".join("      " + x for x in текст.splitlines()))
            if зміни:
                print("    model_diff база → результат:\n" + зміни)

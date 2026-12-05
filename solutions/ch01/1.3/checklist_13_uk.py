"""Завдання 1.3-5. Автоматизовані пункти (А) контрольного переліку п. 1.3.6 для реалізацій Java і Python.

  python solutions/ch01/1.3/checklist_13.py <файл.java|файл.py> [...]

Перевіряються пункти 2, 5, 6, 9 (евристично, за текстом коду); пункт 7 (tsc/mypy) — окремим кроком збирання,
пункти (Р) — рецензентом. Калібрування: еталонні реалізації p13 мають пройти всі перевірки.
"""
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")


def тіло_класу(код: str, імʼя: str) -> str:
    """Текст від оголошення класу до наступного оголошення верхнього рівня (досить для евристик)."""
    м = re.search(rf"^(?:[\w ]*?)(?:class|record|interface)\s+{імʼя}\b.*$", код, re.M)
    if not м:
        return ""
    кінець = re.search(r"^(?:[\w@][\w@ ]*?)?(?:class|record|interface|enum|def|type)\s+\w", код[м.end():], re.M)
    return код[м.start(): м.end() + (кінець.start() if кінець else len(код))]


def java(код: str) -> dict[str, tuple[bool, str]]:
    р = {}
    р["2 Гроші за значенням"] = (bool(re.search(r"\brecord\s+Гроші\b", код)) or "equals(" in тіло_класу(код, "Гроші"),
                                 "record або власний equals")
    sealed = re.search(r"sealed\s+interface\s+Оплата\b|sealed\s+abstract\s+class\s+Оплата\b", код)
    switch_default = re.search(r"switch\s*\(\s*оплата\s*\)[^}]*?\bdefault\b", код, re.S)
    instanceof_chain = len(re.findall(r"instanceof\s+(?:Картка|Бонуси)", код)) >= 1 and "switch" not in код
    р["5 Повнота закритої ієрархії"] = (bool(sealed) and not switch_default and not instanceof_chain,
                                        f"sealed={'так' if sealed else 'ні'}, default у switch={'так' if switch_default else 'ні'}")
    публічні, глибина = [], 0
    for рядок in тіло_класу(код, "Замовлення").splitlines():
        чистий = re.sub(r"//.*", "", рядок).strip()
        if глибина == 1 and re.fullmatch(r"(?:(?:public|protected|private|static|final)\s+)*[\w<>, ?\[\]]+\s+\w+\s*(?:=.*)?;", чистий)                 and not re.match(r"(?:return|throw)", чистий) and "private" not in чистий.split("=")[0]:
            публічні.append(чистий)
        глибина += рядок.count("{") - рядок.count("}")
    р["6 Стан Замовлення закритий"] = (not публічні, "; ".join(публічні[:3]) or "усі поля private")
    порожні = re.findall(r"catch\s*\([^)]*\)\s*\{\s*\}", код)
    р["9 Немає ігнорування помилок"] = (not порожні, f"порожніх catch: {len(порожні)}")
    return р


def python(код: str) -> dict[str, tuple[bool, str]]:
    р = {}
    р["2 Гроші за значенням"] = (bool(re.search(r"@dataclass\((?=[^)]*frozen=True)[^)]*\)\s*\nclass\s+Гроші", код))
                                 or "__eq__" in тіло_класу(код, "Гроші"), "dataclass(frozen=True) або __eq__")
    сума = re.search(r"^(?:type\s+Оплата\s*=|Оплата\s*=\s*(?:Union\[|\w+\s*\|))", код, re.M)
    підкласи = re.search(r"class\s+\w+\(Оплата\)", код)
    wildcard = re.search(r"case\s+_\s*:\s*\n\s*(?!assert_never|typing\.assert_never)", код)
    р["5 Повнота закритої ієрархії"] = (bool(сума) and not wildcard,
                                        f"тип-сума={'так' if сума else 'ні'}, підкласи Оплата={'так' if підкласи else 'ні'}, "
                                        f"case _ без assert_never={'так' if wildcard else 'ні'}")
    з = тіло_класу(код, "Замовлення")
    відкриті = sorted(set(re.findall(r"self\.([^\W_]\w*)\s*(?::[^=\n]+)?=", з)))
    р["6 Стан Замовлення закритий"] = (not відкриті, ", ".join(відкриті) or "усі атрибути з _")
    порожні = re.findall(r"except[^:\n]*:\s*\n?\s*pass\b", код)
    р["9 Немає ігнорування помилок"] = (not порожні, f"except…pass: {len(порожні)}")
    return р


def перевірити(шлях: Path) -> int:
    код = шлях.read_text(encoding="utf-8")
    результат = (java if шлях.suffix == ".java" else python)(код)
    print(f"== {шлях.name}")
    for пункт, (ok, деталь) in результат.items():
        print(f"  [{'+' if ok else '−'}] {пункт:<30} {деталь}")
    провалено = sum(not ok for ok, _ in результат.values())
    print(f"  разом: {len(результат) - провалено}/{len(результат)}")
    return провалено


if __name__ == "__main__":
    файли = [Path(a) for a in sys.argv[1:]] or [Path("chapters/ch01/code/p13/Order.java"), Path("chapters/ch01/code/p13/order.py")]
    sys.exit(1 if sum(перевірити(ф) for ф in файли) else 0)

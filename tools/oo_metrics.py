"""Об'єктні метрики Чідамбера–Кемерера (спрощені) для класів Python-модуля через AST.

Використання:  python tools/oo_metrics.py <модуль.py> [<модуль2.py> ...]

Для кожного класу:
  DIT  — глибина в дереві успадкування (класи модуля; ABC/object = 0);
  NOC  — кількість безпосередніх нащадків у модулі;
  WMC  — кількість методів, визначених у класі (вага методу = 1);
  CBO  — кількість інших класів модуля, на які посилається тіло класу (крім базових);
  LCOM — LCOM1 (без абстрактних методів): пари методів без спільних атрибутів self мінус пари зі спільними (не менше 0).
Підсумок модуля: класи, методи, середні DIT/WMC, сума CBO, дубльовані методи
(тіла, ідентичні за AST, у різних класах), рядки коду (без порожніх і коментарів).
"""
import ast
import sys
from itertools import combinations
from pathlib import Path


def атрибути_self(метод: ast.FunctionDef) -> set[str]:
    return {n.attr for n in ast.walk(метод)
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "self"}


def аналіз(шлях: Path):
    код = шлях.read_text(encoding="utf-8")
    дерево = ast.parse(код)
    класи = {n.name: n for n in дерево.body if isinstance(n, ast.ClassDef)}
    батьки = {імʼя: [b.id for b in к.bases if isinstance(b, ast.Name) and b.id in класи]
              for імʼя, к in класи.items()}

    def dit(імʼя):
        return 0 if not батьки[імʼя] else 1 + max(dit(б) for б in батьки[імʼя])

    рядки = []
    тіла: dict[str, list[str]] = {}
    for імʼя, к in класи.items():
        методи = [n for n in к.body if isinstance(n, ast.FunctionDef)]
        for м in методи:
            ключ = ast.dump(ast.Module(body=м.body, type_ignores=[]))
            тіла.setdefault(ключ, []).append(f"{імʼя}.{м.name}")
        імена = {n.id for n in ast.walk(к) if isinstance(n, ast.Name)} | \
                {n.value for n in ast.walk(к) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        cbo = len((імена & set(класи)) - set(батьки[імʼя]) - {імʼя})
        конкретні = [м for м in методи if not any(
            getattr(d, 'id', getattr(d, 'attr', '')) == 'abstractmethod' for d in м.decorator_list)]
        атр = [атрибути_self(м) for м in конкретні]
        p = sum(1 for a, b in combinations(атр, 2) if not (a & b))
        q = sum(1 for a, b in combinations(атр, 2) if a & b)
        noc = sum(1 for б in батьки.values() if імʼя in б)
        рядки.append((імʼя, dit(імʼя), noc, len(методи), cbo, max(p - q, 0)))
    дублі = sum(len(v) for v in тіла.values() if len(v) > 1 and len({x.split('.')[0] for x in v}) > 1)
    loc = sum(1 for r in код.splitlines() if r.strip() and not r.strip().startswith(("#", '"""')))
    return рядки, дублі, loc


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    for арг in sys.argv[1:]:
        шлях = Path(арг)
        рядки, дублі, loc = аналіз(шлях)
        print(f"== {шлях.name}")
        print(f"{'Клас':<26}{'DIT':>4}{'NOC':>5}{'WMC':>5}{'CBO':>5}{'LCOM':>6}")
        for р in рядки:
            print(f"{р[0]:<26}{р[1]:>4}{р[2]:>5}{р[3]:>5}{р[4]:>5}{р[5]:>6}")
        n = len(рядки)
        print(f"Підсумок: класів {n}; методів {sum(р[3] for р in рядки)}; "
              f"макс. DIT {max(р[1] for р in рядки)}; сер. WMC {sum(р[3] for р in рядки) / n:.2f}; "
              f"сума CBO {sum(р[4] for р in рядки)}; дубльованих методів {дублі}; LOC {loc}")
        print()


if __name__ == "__main__":
    main()

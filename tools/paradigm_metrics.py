"""Структурні метрики Python-модулів для порівняння парадигм (підрозділ 1.1).

  python -I tools/paradigm_metrics.py <файл.py> [...]

Для кожного модуля: логічні рядки коду (без коментарів, порожніх і рядків документації), функції верхнього
рівня, класи, методи, присвоєння в елементи/атрибути (мутації спільних структур), лямбда-вирази,
виклики поліморфних (абстрактних) методів не визначаються — лише структурні ознаки.
"""
import ast
import io
import sys
import tokenize

sys.stdout.reconfigure(encoding="utf-8")


def loc(source: str) -> int:
    lines = set()
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type not in (tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT,
                            tokenize.DEDENT, tokenize.ENDMARKER, tokenize.STRING):
            lines.add(tok.start[0])
    return len(lines)


def metrics(path: str) -> dict:
    src = open(path, encoding="utf-8").read()
    tree = ast.parse(src)
    funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
    classes = [n for n in tree.body if isinstance(n, ast.ClassDef)]
    methods = sum(isinstance(m, ast.FunctionDef) for c in classes for m in c.body)
    mutations = sum(1 for n in ast.walk(tree) if isinstance(n, (ast.Assign, ast.AugAssign))
                    for t in (n.targets if isinstance(n, ast.Assign) else [n.target])
                    if isinstance(t, ast.Subscript))
    lambdas = sum(isinstance(n, ast.Lambda) for n in ast.walk(tree))
    abstract = sum(1 for c in classes for b in c.bases if isinstance(b, ast.Name) and b.id == "ABC")
    return {"рядків коду": loc(src), "функцій": len(funcs), "класів": len(classes), "методів": methods,
            "абстракцій (ABC)": abstract, "мутацій структур": mutations, "лямбд": lambdas}


rows = [(p.split("/")[-1].split("\\")[-1], metrics(p)) for p in sys.argv[1:]]
keys = list(rows[0][1])
print(f"{'Модуль':<22}" + "".join(f"{k:>18}" for k in keys))
for name, m in rows:
    print(f"{name:<22}" + "".join(f"{m[k]:>18}" for k in keys))

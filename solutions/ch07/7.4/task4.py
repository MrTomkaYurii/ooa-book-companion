"""FOR UKRAINIAN TEXT: recorded LLM experiment on the Ukrainian model and specifications.

Завдання 7.4-4. Розширення правила Г10 іншими нестандартними конструкціями.

Кандидатні правила (кожне — регулярний вираз над текстом відповіді, рушій Eclipse OCL їх не відхиляє):
  Г10а  `=>` замість `implies` (у будь-якому місці, зокрема в тілі ітератора);
  Г10б  `matches` з подвійним екрануванням (`\\\\d`): у рядку OCL це літерал `\\d`, а не клас цифр;
  Г10в  ланцюжок `a = b = c` без дужок на одному рівні.
Скрипт нічого не викликає в моделі: береться вже збережений вміст `runs/` книги. Для кожної відповіді
з дійсних (за рушієм і наявним Г10) показано, чи спрацювало нове правило, і яким був вердикт оракула
знімків: «еквівалентне» (правило було б хибним спрацюванням) чи ні.
"""
import collections
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
P74 = ROOT / "chapters/ch07/code/p74"
sys.path.insert(0, str(P74))
import ocl_llm as L  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

STR = re.compile(r"'(?:[^'\\]|\\.)*'")


def strip_strings(t):
    return STR.sub("'…'", t)


def g10a(t):
    return bool(re.search(r"(?<![<>=!])=>", strip_strings(t)))


def g10b(t):
    return any("\\\\" in s for s in STR.findall(t) if "matches" in t)


def g10c(t):
    """Дві операції `=` на одному рівні дужок без логічного сполучника між ними."""
    s = strip_strings(t)
    s = re.sub(r"<>|>=|<=", " ", s)
    stack, cur = [0], [0]          # лічильник «=» на поточному рівні від останнього сполучника
    toks = re.finditer(r"\(|\)|\band\b|\bor\b|\bimplies\b|\bxor\b|\bif\b|\bthen\b|\belse\b|\bendif\b|\bin\b|,|\||=", s)
    cnt = [0]
    for m in toks:
        x = m.group(0)
        if x == "(":
            stack.append(cnt[-1]); cnt.append(0)
        elif x == ")":
            cnt.pop() if len(cnt) > 1 else None
            if stack:
                stack.pop()
        elif x == "=":
            cnt[-1] += 1
            if cnt[-1] > 1:
                return True
        else:
            cnt[-1] = 0
    return False


RULES = {"Г10а `=>`": g10a, "Г10б matches \\\\": g10b, "Г10в a = b = c": g10c}


def main():
    confs = sorted(p.stem for p in (P74 / "runs").glob("*.jsonl") if not p.stem.startswith("_"))
    total = collections.Counter()
    hits = collections.defaultdict(list)
    for conf in confs:
        rows = L.evaluate(conf)
        for r in rows:
            total["відповідей"] += 1
            if r["valid"]:
                total["дійсних за рушієм і Г10"] += 1
            for name, f in RULES.items():
                if f(r["ocl"]):
                    hits[name].append((conf, r["id"], r["valid"], r["verdict"], r["ocl"]))
    print(f"Конфігурацій: {len(confs)}; відповідей {total['відповідей']}; дійсних {total['дійсних за рушієм і Г10']}\n")
    for name in RULES:
        h = hits[name]
        valid = [x for x in h if x[2]]
        print(f"=== {name}: збігів у всіх відповідях {len(h)}; серед них дійсних {len(valid)}")
        print("    вердикти дійсних:", dict(collections.Counter(x[3] for x in valid)))
        for conf, tid, ok, v, text in h[:8]:
            print(f"    {conf:8} {tid:4} дійсне={ok!s:5} {v:14} {text[:200]!r}")
        print()
    changed = {(c, t) for n in RULES for c, t, ok, v, _ in hits[n] if ok}
    print(f"Усього відповідей, чий вердикт змінить хоча б одне нове правило (дійсні → недійсні): {len(changed)}")
    good = {(c, t) for n in RULES for c, t, ok, v, _ in hits[n] if ok and v == 'еквівалентне'}
    print(f"Серед них еквівалентних еталону (хибні спрацювання): {len(good)}")


main()

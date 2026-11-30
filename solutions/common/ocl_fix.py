"""Механічне виправлення типових СИНТАКСИЧНИХ помилок OCL у відповідях LLM (без зміни змісту).

Потрібне, щоб окремо виміряти зміст виразів, які рушій інакше відкидає цілком. Сирий результат
завжди подається поруч.
  exists(v : T | тіло)          -> T.allInstances()->exists(v | тіло)      (так само forAll)
  X.всі.f(…)  (вигадане «всі»)  -> X.allInstances()->f(…)
  .forall(, → , «. size()»      -> ->forAll(, implies, ->size()
  if … then … endif без else    -> … else true endif
"""
import re

COLLECTION = ("forAll", "forall", "exists", "select", "size", "isEmpty", "notEmpty", "collect", "sum")


def add_else(text):
    tokens = re.split(r"(\bif\b|\belse\b|\bendif\b)", text)
    stack, out = [], []
    for token in tokens:
        if token == "if":
            stack.append(False)
        elif token == "else" and stack:
            stack[-1] = True
        elif token == "endif" and stack:
            if not stack.pop():
                out.append("else true ")
        out.append(token)
    return "".join(out)


def fix(expression):
    text = expression.replace("→", " implies ")
    text = re.sub(r"(?<![>.\w])(exists|forAll)\(\s*([\wʼ]+)\s*:\s*([\wʼ]+)\s*\|", r"\3.allInstances()->\1(\2 |", text)
    text = re.sub(r"\.всі\s*\.\s*", ".allInstances().", text)
    names = "|".join(COLLECTION)
    # крапка перед операцією колекції після allInstances(), дужки або множинної ролі
    text = re.sub(r"(allInstances\(\)|\)|\.доставки|\.платежі|\.позиції)\s*\.\s*(" + names + r")\s*\(", r"\1->\2(", text)
    text = text.replace("->forall(", "->forAll(")
    return " ".join(add_else(text).split())

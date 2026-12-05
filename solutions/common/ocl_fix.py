"""Mechanical repair of typical SYNTAX errors in OCL from LLM answers (the meaning is not changed).

Needed to measure separately the content of expressions that the engine would otherwise reject as a whole.
The raw result is always reported next to it.
  exists(v : T | body)          -> T.allInstances()->exists(v | body)      (forAll likewise)
  X.всі.f(…)  (invented "всі" = all)  -> X.allInstances()->f(…)
  .forall(, → , ". size()"      -> ->forAll(, implies, ->size()
  if … then … endif without else    -> … else true endif

The Ukrainian names in the patterns match the recorded LLM answers, which are kept as they were produced.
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
    text = re.sub(r"\.(?:всі|all)\s*\.\s*", ".allInstances().", text)
    names = "|".join(COLLECTION)
    # a dot before a collection operation after allInstances(), a parenthesis or a many-valued role
    text = re.sub(r"(allInstances\(\)|\)|\.доставки|\.платежі|\.позиції|\.deliveries|\.payments|\.items)\s*\.\s*(" + names + r")\s*\(", r"\1->\2(", text)
    text = text.replace("->forall(", "->forAll(")
    return " ".join(add_else(text).split())

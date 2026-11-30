"""Завдання 2.3-4. Драйвер злиття Git для моделей PlantUML: тристороннє злиття на рівні елементів моделі.

Реєстрація (з кореня репозиторію з моделями):
  git config merge.puml.name  "семантичне злиття PlantUML"
  git config merge.puml.driver "python <шлях>/merge_puml.py %O %A %B"
  echo "*.puml merge=puml" >> .gitattributes

Git викликає драйвер з трьома файлами: %O — спільний предок, %A — наша версія (сюди пишеться результат),
%B — їхня версія. Код повернення 0 — злито без конфліктів, 1 — є конфлікти (маркери в результаті).

Правила:
  • файл ділиться на блоки класифікаторів (class/enum/interface … { … }) і решту рядків (асоціації тощо);
  • член класифікатора ідентифікується ІМЕНЕМ (атрибут — до «:», літерал — увесь рядок), тож додавання
    різних членів в одне місце (лістинг 2.14) — не конфлікт, а об’єднання;
  • для кожного члена — стандартне тристороннє правило: однакові зміни → приймаються; змінено з одного
    боку → приймається зміна; змінено з обох боків по-різному (той самий атрибут, різні типи) → КОНФЛІКТ;
  • видалення класифікатора з одного боку й зміна його з іншого → КОНФЛІКТ;
  • решта рядків зливається як множина з порядком «нашої» версії; нові рядки «їхньої» — перед @enduml.
"""
import re
import sys
from pathlib import Path

HEAD = re.compile(r"^\s*(abstract\s+)?(class|enum|interface)\s+\"?([^\s\"{<]+)")


def розібрати(text):
    """→ (порядок елементів, {класифікатор: (заголовок, {імʼя: рядок}, [порядок імен])}, решта рядків)."""
    order, blocks, rest = [], {}, []
    cur = None
    for line in text.splitlines():
        if cur is None:
            m = HEAD.match(line)
            if m and line.rstrip().endswith("{"):
                cur = m.group(3)
                blocks[cur] = (line, {}, [])
                order.append(("block", cur))
                continue
            order.append(("line", line))
            rest.append(line)
        else:
            if line.strip() == "}":
                cur = None
                continue
            if not line.strip():
                continue
            name = line.split(":")[0].strip() if ":" in line else line.strip()
            blocks[cur][1][name] = line
            blocks[cur][2].append(name)
    return order, blocks, rest


def злити_значення(o, a, b):
    if a == b:
        return a, False
    if a == o:
        return b, False
    if b == o:
        return a, False
    return None, True


def злити(O, A, B):
    oo, ob, orest = розібрати(O)
    ao, ab, arest = розібрати(A)
    bo, bb, brest = розібрати(B)
    out, конфлікти = [], 0

    def блок(name):
        nonlocal конфлікти
        o, a, b = ob.get(name), ab.get(name), bb.get(name)
        if a is None or b is None:               # видалено з одного боку
            інший = b if a is None else a
            if o is not None and інший is not None and інший[1] != o[1]:
                конфлікти += 1
                return [f"<<<<<<< наша версія: {'видалено' if a is None else 'змінено'} {name}",
                        *(([a[0], *a[1].values(), "}"]) if a else []), "=======",
                        *(([b[0], *b[1].values(), "}"]) if b else []), f">>>>>>> їхня версія"]
            if o is not None:                     # видалено з одного боку, без змін з іншого → видалити
                return []
            src = a or b                          # новий з одного боку
            return [src[0], *src[1].values(), "}"]
        om = o[1] if o else {}
        names = list(a[2]) + [n for n in b[2] if n not in a[2]]
        lines = [a[0]]
        for n in names:
            v, conflict = злити_значення(om.get(n), a[1].get(n), b[1].get(n))
            if conflict:
                конфлікти += 1
                lines += ["<<<<<<< наша версія", a[1].get(n) or f"'(видалено {n})", "=======",
                          b[1].get(n) or f"'(видалено {n})", ">>>>>>> їхня версія"]
            elif v is not None:
                lines.append(v)
        return lines + ["}"]

    виведені = set()
    oset, bset = set(orest), set(brest)

    видалені_ними = oset - bset
    for kind, x in ao:
        if kind == "block":
            out += блок(x)
            виведені.add(x)
        elif x.strip() == "@enduml":
            for kind2, y in bo:                    # нові класифікатори й рядки «їхньої» версії
                if kind2 == "block" and y not in ab and y not in виведені:
                    out += блок(y)
                    виведені.add(y)
                elif kind2 == "line" and y not in oset and y not in set(arest) and y.strip():
                    out.append(y)
            out.append(x)
        elif x not in видалені_ними:
            out.append(x)
    for name in ob:                                # класифікатор, видалений нами і змінений ними
        if name not in ab and name in bb and name not in виведені:
            out += блок(name)
    return "\n".join(out) + "\n", конфлікти


def main():
    O, A, B = (Path(p).read_text(encoding="utf-8") for p in sys.argv[1:4])
    result, конфлікти = злити(O, A, B)
    Path(sys.argv[2]).write_text(result, encoding="utf-8")
    return 1 if конфлікти else 0


if __name__ == "__main__":
    sys.exit(main())

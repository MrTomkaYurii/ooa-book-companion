"""Завдання 7.2-6. Передумови й постумови OCL від LLM: без автомата та з автоматом і рамками.

  python solutions/ch07/7.2/llm_contracts.py   (відповіді в runs/)

Передумови й постумови трьох операцій у contracts_v5.ct замінюються згенерованими; ефекти, рамки й решта
контрактів лишаються еталонними. Тому мутаційний аналіз ефекту вимірює силу саме згенерованих тверджень.
Для порівняння так само виміряно еталон v5 і варіант «без передумов і постумов» у цих операціях.
"""
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_uk import HERE, P72, ROOT, analyse, cs, run  # noqa: E402

sys.path.insert(0, str(ROOT / "solutions/common"))
sys.stdout.reconfigure(encoding="utf-8")
from javarun import run as java  # noqa: E402
from llm import ask  # noqa: E402
from ocl_fix import fix  # noqa: E402

CT, OCL = P72 / "contracts_v5.ct", P72 / "delivery_v6.ocl"
REFERENCE = CT.read_text(encoding="utf-8")
P71 = ROOT / "chapters/ch07/code/p71-uk"
OPS = {
    "платіжПідтверджено": ("платіжПідтверджено(замовлення : Замовлення, сума : Real)",
                           "платіжний провайдер підтверджує, що клієнт повністю оплатив замовлення онлайн"),
    "скасуватиЗамовлення": ("скасуватиЗамовлення(замовлення : Замовлення)",
                            "клієнт скасовує своє замовлення; якщо гроші вже сплачено, їх повертають"),
    "підтвердитиДоставку": ("підтвердитиДоставку(замовлення : Замовлення, код : String)",
                            "курʼєр підтверджує вручення замовлення за кодом клієнта; готівку сплачують під час вручення"),
}
FRAMES = {op: re.search(rf"(?ms)^операція {op}\(.*?^\s*зміни:\s*([^\n]+)", REFERENCE).group(1) for op in OPS}
MODEL_TEXT = cs.MODEL.read_text(encoding="utf-8")
SM_TEXT = cs.SM.read_text(encoding="utf-8")


def prompt(rich):
    text = f"""Ти — аналітик. За моделлю предметної області напиши контракти OCL 2.4 (передумови й постумови) для трьох
системних операцій. Ролі асоціацій мають імена класів з малої літери: клієнт, замовлення, продавець, позиції,
товар, товари, платежі, доставка, доставки, курʼєр. Суму замовлення дає готове означення
замовлення.сумаЗначення : Real. Гроші — тип значення з атрибутами сума й валюта. Літерали переліків пиши з
кваліфікацією: СтатусЗамовлення::створено.
Операції:
""" + "".join(f"- {sig} — {what}\n" for sig, what in OPS.values()) + f"""
Формат відповіді — один блок ```, для кожної операції:
context Система::<сигнатура>
pre <імʼя>: <вираз>
post <імʼя>: <вираз>

[МОДЕЛЬ]
{MODEL_TEXT}
"""
    if rich:
        text += f"\n[АВТОМАТ СТАНІВ ЗАМОВЛЕННЯ]\n{SM_TEXT}\n[РАМКИ — що кожна операція має право змінювати]\n"
        text += "".join(f"{op}: {frame}\n" for op, frame in FRAMES.items())
    return text


def parse(answer):
    body = "\n".join(re.findall(r"```[A-Za-z]*[ \t]*\r?\n(.*?)```", answer, re.S)) or answer
    body = re.sub(r"--[^\n]*", "", re.sub(r"(?m)^\s*(end)?package.*$", "", body))
    out = {}
    for block in re.split(r"(?m)^\s*context\s+", body)[1:]:
        op = next((o for o in OPS if o in block.split("\n", 1)[0]), None)
        if not op:
            continue
        parts = re.split(r"(?m)^\s*(pre|post)\b", block)
        clauses = []
        for kind, chunk in zip(parts[1::2], parts[2::2]):
            m = re.match(r"\s*([\w\dʼ]*)\s*:(?!:)(.*)", chunk, re.S)
            if m:
                name = m.group(1) or f"{kind}{len(clauses) + 1}"
                clauses.append((kind, name, " ".join(m.group(2).split())))
        out[op] = clauses
    return out


def substitute(clauses_by_op):
    """Контракти v5, у трьох операціях яких твердження замінено на clauses_by_op."""
    lines, op, out = REFERENCE.split("\n"), None, []
    for line in lines:
        m = re.match(r"операція\s+([^\s(]+)", line)
        if m:
            op = m.group(1)
        if op in OPS and re.match(r"\s+(pre|post)\s", line):
            continue
        if op in OPS and line.strip() == "ефект:":
            out += [f"  pre {n}: {e}" for k, n, e in clauses_by_op.get(op, []) if k == "pre"]
        if op in OPS and line == "кінець":
            out += [f"  post {n}: {e}" for k, n, e in clauses_by_op.get(op, []) if k == "post"]
            op = None
        out.append(line)
    return "\n".join(out)


def typecheck(found, tag):
    definition = ("context Замовлення def: сумаЗначення : Real = self.позиції->collect(п | п.ціна.сума * "
                  "п.кількість)->sum()")
    jobs = [f"# {op} {kind} {name}\n{definition}\ncontext Система::{OPS[op][0]} : OclVoid\n{kind} {name}: {expr}"
            for op, clauses in found.items() for kind, name, expr in clauses]
    path = HERE / "runs" / f"{tag}.jobs.txt"
    path.write_text("\n====\n".join(jobs) + "\n", encoding="utf-8", newline="\n")
    _, out, err = java([P71 / "OclTypeCheck.java"], [P71 / "domain_v5_typed.ecore", path])
    summary = re.search(r"Підсумок: розібрано без помилок (\d+), з помилками (\d+)", out)
    bad = re.findall(r"(?m)^ПОМ\s+([^\n]*)\n      ([^\n]*)", out)
    return (summary.groups() if summary else None), bad, err


def measure(text, label):
    path = Path(tempfile.mkdtemp()) / "contracts.ct"
    path.write_text(text, encoding="utf-8")
    mutants = [m for m in cs.mutants(text.split("\n")) if m[1] in OPS]
    base, rows = analyse(path, OCL, mutants=mutants)
    killed = sum(bool(r[4]) for r in rows)
    post = sum("КО5" in r[4] for r in rows)
    print(f"   {label}: хибних зауважень на правильному ефекті {len(base)}; мутантів {len(rows)}, "
          f"виявлено {killed}, з них постумовами (КО5) {post}")
    for rule, file, step, message in sorted(base)[:8]:
        print(f"      [{rule}] {file}:{step} {message[:170]}")


def main():
    (HERE / "runs").mkdir(exist_ok=True)
    print("== Порівняльні точки")
    reference = parse("\n".join(f"context Система::{OPS[op][0]}\n" + "\n".join(
        x.strip() for x in re.search(rf"(?ms)^операція {op}\(.*?^кінець", REFERENCE).group(0).split("\n")
        if re.match(r"\s+(pre|post)\s", x)) for op in OPS))
    assert substitute(reference).split() == REFERENCE.split()
    measure(REFERENCE, "еталон v5")
    measure(substitute({}), "без передумов і постумов")
    for rich, title, tag in ((False, "лише модель", "plain"), (True, "модель + автомат + рамки", "rich")):
        for seed in (1, 2, 3):
            record = ask(HERE, f"ct_{tag}_s{seed}", prompt(rich), seed=seed, num_predict=3000)
            found = parse(record["content"])
            counts = [f"{op}: pre {sum(c[0] == 'pre' for c in v)}, post {sum(c[0] == 'post' for c in v)}"
                      for op, v in found.items()]
            print(f"== {title}, прогін {seed} ({record['eval_count']} токенів, {record['done_reason']})")
            print("   " + "; ".join(counts))
            if not found:
                continue
            total, bad, err = typecheck(found, f"ct_{tag}_s{seed}")
            print(f"   типи: без помилок {total[0]}, з помилками {total[1]}" if total else f"   типи: збій {err[-200:]}")
            for name, message in bad[:6]:
                print(f"      {name}: {message[:170]}")
            text = substitute(found)
            (HERE / "runs" / f"ct_{tag}_s{seed}.ct").write_text(text, encoding="utf-8", newline="\n")
            measure(text, "виконання й мутанти")
            fixed = {op: [(k, n, fix(e)) for k, n, e in clauses] for op, clauses in found.items()}
            if fixed != found:
                total, bad, err = typecheck(fixed, f"ct_{tag}_s{seed}.fixed")
                print(f"   після виправлення лише синтаксису: типи без помилок {total[0]}, з помилками {total[1]}"
                      if total else f"   типи: збій {err[-200:]}")
                for name, message in bad[:8]:
                    print(f"      {name}: {message[:170]}")
                text = substitute(fixed)
                (HERE / "runs" / f"ct_{tag}_s{seed}.fixed.ct").write_text(text, encoding="utf-8", newline="\n")
                measure(text, "після виправлення синтаксису: виконання й мутанти")


if __name__ == "__main__":
    main()

"""Section 4.4. Mutation evaluation of "oracles" for generated domain models.

  python chapters/ch04/code/p44/mutate_domain.py

Typical errors reported by studies of 2023–2026 for LLM-generated models (invented elements, foreign keys,
operations in an analysis model, missed links, wrong multiplicities, synonyms instead of terms) are introduced one at
a time into the canonical model v2. For each mutant the structural check tools/check_domain_model.py (A1–A5,
section 5.2) and the grounding check tools/model_grounding.py (G1–G3) are run; a mutant counts as detected if the
number of findings grows compared with the reference. As in the book, the model and texts analysed are Ukrainian.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SRC = ROOT / "chapters/ch02/code/frozen-uk/domain_v2.puml"
OUT = Path(__file__).resolve().parent / "mutants"
P43 = ROOT / "chapters/ch04/code/p43-uk"
TEXTS = [str(P43 / "requirements_v4.json"), str(P43 / "uc_specs_v2.md"), str(P43 / "stories_v2.feature"),
         "--glossary", str(ROOT / "chapters/ch05/glossary_delivery_platform_uk.csv")]


def add_member(t, cls, member):
    return re.sub(r"(class " + cls + r" \{\n)", r"\1  " + member + "\n", t, count=1)


MUT = [
    ("M1", "invented class",
     lambda t: t.replace("@enduml", 'class ПрограмаЛояльності {\n  бали : Integer\n}\n'
                         'Клієнт "1" -- "0..1" ПрограмаЛояльності : бере участь >\n@enduml')),
    ("M2", "invented attribute Courier.rating", lambda t: add_member(t, "Курʼєр", "рейтинг : Real")),
    ("M3", "foreign key customerId", lambda t: add_member(t, "Замовлення", "клієнтId : Integer")),
    ("M4", "attribute with a class type", lambda t: add_member(t, "Замовлення", "клієнт : Клієнт")),
    ("M5", "operation place()", lambda t: add_member(t, "Замовлення", "+оформити()")),
    ("M6", "missing association Order—Payment",
     lambda t: t.replace('Замовлення "1" -- "0..*" Платіж : оплачується >\n', "")),
    ("M7", "multiplicity of items 0..*",
     lambda t: t.replace('Замовлення "1" *-- "1..*" ПозиціяЗамовлення', 'Замовлення "1" *-- "0..*" ПозиціяЗамовлення')),
    ("M8", "composite multiplicity 1..*",
     lambda t: t.replace('Продавець "1" *-- "0..*" Товар', 'Продавець "1..*" *-- "0..*" Товар')),
    ("M9", "association without a name",
     lambda t: t.replace('Доставка : доставляється >', 'Доставка')),
    ("M10", "synonym Driver instead of Courier", lambda t: t.replace("Курʼєр", "Водій")),
]


def counts(path):
    a = subprocess.run([sys.executable, str(ROOT / "tools/check_domain_model.py"), str(path)],
                       capture_output=True, text=True, encoding="utf-8")
    na = len(re.findall(r"^\s*\[?A\d", a.stdout, re.M)) or (0 if "No violations" in a.stdout else
                                                          len([l for l in a.stdout.splitlines() if "A" in l[:8]]))
    g = subprocess.run([sys.executable, str(ROOT / "tools/model_grounding.py"), str(path)] + TEXTS,
                       capture_output=True, text=True, encoding="utf-8")
    m = re.search(r"G1 — (\d+), G2 — (\d+), G3 — (\d+)", g.stdout)
    return na, tuple(int(x) for x in m.groups()), a.stdout


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(exist_ok=True)
    base_a, base_g, _ = counts(SRC)
    print(f"Reference domain_v2.puml: A1–A5 — {base_a}; G1/G2/G3 — {base_g}")
    print(f"{'mutant':<6} {'error':<40} {'A':>3} {'G1':>3} {'G2':>3} {'G3':>3}  detected by")
    src = SRC.read_text(encoding="utf-8")
    found = 0
    for code, name, f in MUT:
        t = f(src)
        assert t != src, code
        p = OUT / f"{code}.puml"
        p.write_text(t, encoding="utf-8")
        na, g, out = counts(p)
        by = []
        if na > base_a:
            by.append("structure")
        if g[0] > base_g[0] or g[1] > base_g[1]:
            by.append("grounding")
        if g[2] > base_g[2]:
            by.append("missing link")
        found += bool(by)
        print(f"{code:<6} {name:<40} {na:>3} {g[0]:>3} {g[1]:>3} {g[2]:>3}  {', '.join(by) or 'NO'}")
    print(f"Mutants detected: {found} of {len(MUT)}")


if __name__ == "__main__":
    main()

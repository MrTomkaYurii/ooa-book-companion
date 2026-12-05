"""Exercise 4.4-2. req2model.py with word form normalisation instead of truncation.

FOR UKRAINIAN TEXT: the experiment was run for the Ukrainian text, so the inputs, prompts, rules and output below stay Ukrainian.

Завдання 4.4-2. req2model.py з нормалізацією словоформ замість обрізання до основи.

  python solutions/ch04/4.4/req2model_lemma.py

Якщо встановлено морфологічний аналізатор pymorphy3 зі словником української мови
(pip install pymorphy3 pymorphy3-dicts-uk), використовується справжня лематизація. Інакше —
СПРОЩЕНИЙ стемер (відсікання відмінкових і дієслівних закінчень), що НЕ є морфологічним аналізом;
звіт завжди називає, який режим спрацював. Евристики вилучення кандидатів — з req2model.py без змін,
змінюється лише порівняння з еталоном і групування класів.
"""
import io
import re
import sys
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
import req2model_uk as r2m  # noqa: E402

try:
    import pymorphy3

    _analyzer = pymorphy3.MorphAnalyzer(lang="uk")
    MODE = "pymorphy3 (морфологічний аналізатор)"

    def lemma(word):
        return _analyzer.parse(word.lower())[0].normal_form
except Exception:
    MODE = "СПРОЩЕНИЙ стемер за закінченнями (pymorphy3 не встановлено)"
    ENDINGS = sorted("""ами ями ові еві єві ого ому ими іми ах ях ів їв ей ою ею єю ом ем єм ам ям ий ій їй ої
    ої ть ти тися є ю у а я і ї о е и ь""".split(), key=len, reverse=True)

    def lemma(word):
        w = word.lower().replace("'", "ʼ")
        for e in ENDINGS:
            if w.endswith(e) and len(w) - len(e) >= 3:
                return w[:-len(e)]
        return w

ORIGINAL_STEM = r2m.stem


def run(kind, normalizer):
    if normalizer:
        r2m.stem = lambda w, n=None: lemma(w)
    else:
        r2m.stem = ORIGINAL_STEM
    P43 = ROOT / "chapters/ch04/code/p43-uk"
    args = [kind, P43 / "requirements_v4.json", P43 / "uc_specs_v2.md", P43 / "stories_v2.feature",
            ROOT / "chapters/ch02/code/frozen-uk/domain_v2.puml", P43 / "order_states_v4.puml",
            P43 / "uc_v3_client.puml", P43 / "uc_v3_seller_courier.puml"]
    old = sys.argv
    sys.argv = ["req2model.py", *map(str, args)]
    buf = io.StringIO()
    buf.reconfigure = lambda **_k: None
    try:
        with redirect_stdout(buf):
            r2m.main()
    finally:
        sys.argv = old
    rows = {}
    for line in buf.getvalue().splitlines():
        m = re.match(r"^(актори|прецеденти|класи|атрибути|події)\s+(\d+)\s+\d+\s+\d+ з \d+\s+(\S+)\s+(\S+)\s+(\S+)", line)
        if m:
            rows[m.group(1)] = (int(m.group(2)), m.group(3), m.group(4), m.group(5))
    return rows


print("Режим нормалізації:", MODE)
for kind in ("I1", "I2", "I3"):
    base, new = run(kind, False), run(kind, True)
    print(f"== вхід {kind}: (кандидатів; точність; повнота; F1)")
    print(f"   {'вид':<12}{'оригінал':<28}{'з нормалізацією':<28}")
    for k in base:
        fmt = lambda t: f"{t[0]:>3}; {t[1]}; {t[2]}; {t[3]}"
        print(f"   {k:<12}{fmt(base[k]):<28}{fmt(new[k]):<28}")

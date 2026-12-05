"""Exercise 4.4-2. req2model.py with word form normalisation instead of truncation.

  python solutions/ch04/4.4/req2model_lemma.py

Normalisation is a SIMPLIFIED rule-based lemmatiser (inflection endings -s, -es, -ies, -ed, -ing and a few irregular
forms); it is not a morphological analyser. The extraction heuristics of req2model.py are unchanged: only the grouping
of classes and the comparison with the reference change.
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
import req2model as r2m  # noqa: E402

IRREGULAR = {"paid": "pay", "made": "make", "sent": "send", "gave": "give", "given": "give", "took": "take",
             "taken": "take", "lent": "lend", "has": "have"}


def lemma(word):
    w = word.lower()
    if w in IRREGULAR:
        return IRREGULAR[w]
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith(("sses", "ches", "shes", "xes")):
        return w[:-2]
    for end in ("ing", "ed"):
        if w.endswith(end) and len(w) - len(end) >= 3:
            w = w[:-len(end)]
            if len(w) > 2 and w[-1] == w[-2] and w[-1] not in "lsz":
                return w[:-1]
            return w[:-1] if w.endswith("e") else w
    if w.endswith("s") and not w.endswith("ss") and len(w) > 3:
        w = w[:-1]
    return w[:-1] if w.endswith("e") and len(w) > 3 else w


ORIGINAL_STEM = r2m.stem


def run(kind, normalise):
    r2m.stem = (lambda w, n=None: lemma(w)) if normalise else ORIGINAL_STEM
    P43 = ROOT / "chapters/ch04/code/p43"
    args = [kind, P43 / "requirements_v4.json", P43 / "uc_specs_v2.md", P43 / "stories_v2.feature",
            ROOT / "chapters/ch02/code/p23/models/domain_v2.puml", P43 / "order_states_v4.puml",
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
        m = re.match(r"^(actors|use cases|classes|attributes|events)\s+(\d+)\s+\d+\s+\d+ of \d+\s+(\S+)\s+(\S+)\s+(\S+)",
                     line)
        if m:
            rows[m.group(1)] = (int(m.group(2)), m.group(3), m.group(4), m.group(5))
    return rows


print("Normalisation: simplified rule-based lemmatiser")
for kind in ("I1", "I2", "I3"):
    base, new = run(kind, False), run(kind, True)
    print(f"== input {kind}: (candidates; precision; recall; F1)")
    print(f"   {'kind':<12}{'original':<28}{'with normalisation':<28}")
    for k in base:
        fmt = lambda t: f"{t[0]:>3}; {t[1]}; {t[2]}; {t[3]}"
        print(f"   {k:<12}{fmt(base[k]):<28}{fmt(new[k]):<28}")

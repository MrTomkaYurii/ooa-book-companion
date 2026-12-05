"""Checking the project glossary: form of definitions, synonyms in texts, coverage of models, provenance of terms
(section 5.1).

  python tools/glossary_check.py <glossary.csv> <requirements.json> <texts: specs.md stories.feature ...>
                                 --models <domain.puml> <machine.puml> [--summary out.json]

FOR UKRAINIAN TEXT. The experiment of the book analyses a Ukrainian glossary and Ukrainian project texts, so the
language rules (stems, stop words, definition openers), the CSV field names and the quoted terms in the output are
Ukrainian. Only the messages are in English.

Glossary: CSV ";" with the fields термін;вид;визначення;синоніми;контекст;джерело;статус;елемент_моделі
(term; kind; definition; synonyms; context; source; status; model element).
Checks (codes GR — table 5.10):
  GR1 — mandatory fields missing (kind, definition, context, source, status);
  GR2 — the definition is not genus-differentia: begins with "this is", "when", "that which", "if" or the term itself;
  GR3 — circular definition: a term defined through itself, or two terms through each other;
  GR4 — vague words in the definition (dictionary of section 4.1);
  GR5 — a synonym used in project texts instead of the term;
  GR6 — a model element (class, attribute, state, event) without a glossary term;
  GR7 — an unsupported term: absent from project texts and not linked to a model element;
  GR8 — a term with the source "LLM" or the status "proposed" without expert confirmation;
  GR9 — (information) frequent concepts of the texts absent from the glossary — candidate terms.
"""
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from req_check_uk import VAGUE  # noqa: E402  (Ukrainian dictionary)
from req2model import is_verb, is_adj  # noqa: E402

W = r"[А-ЯІЇЄҐа-яіїєґʼ']+"
STOP = set("""це коли який яка яке які що якщо те для від до при після через або та і й з із на в у не по
система системи систему повинна повинен повинно вимога вимоги вимог стан стані крок кроку сценарій розширення
розширень прецедент прецедента гарантії гарантія передумови тригер дано тоді хоче хочу його функціонал основний
основного сценарію зацікавлені інтереси мінімальні рівень актор""".split())


def stem(w, n=5):
    return w.lower().replace("'", "ʼ")[:n]


def parts(term):
    ws = re.findall(r"[А-ЯІЇЄҐ]?[а-яіїєґʼ']+", term)
    return [w for w in ws if len(w) > 2]


def stems_of(term):
    return {stem(p) for p in parts(term)}


def load_model(dom, sm):
    els = []
    cur = None
    for line in Path(dom).read_text(encoding="utf-8").splitlines():
        h = re.match(r"\s*class\s+(\S+)\s*(<<[^>]+>>)?\s*\{", line)
        if h:
            cur = h.group(1) if not h.group(2) else None
            if cur:
                els.append(("клас", cur))
            continue
        if line.strip() == "}" or re.match(r"\s*enum\s", line):
            cur = None
        elif cur:
            a = re.match(r"\s*/?(" + W + r")\s*:", line)
            if a:
                els.append(("атрибут", f"{cur}.{a.group(1)}"))
    for line in Path(sm).read_text(encoding="utf-8").splitlines():
        t = re.match(r"\s*(\S+)\s*-->\s*(\S+)\s*(?::\s*([^/]+))?", line)
        if t:
            for s in (t.group(1), t.group(2)):
                if s != "[*]" and ("стан", s) not in els:
                    els.append(("стан", s))
            ev = re.sub(r"\[[^\]]*\]", "", t.group(3) or "").strip()
            if ev and not ev.startswith("after") and ("подія", ev) not in els:
                els.append(("подія", ev))
    return els


CATEGORY = {"найвищий ступінь": "superlative", "суб'єктивна оцінка": "subjective judgement",
            "нечіткі прислівники й прикметники": "vague adverbs and adjectives", "відкритий перелік": "open-ended list",
            "лазівка": "loophole", "порівняння без еталона": "comparison without a reference",
            "займенник без антецедента": "pronoun without an antecedent"}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    summary = None
    if "--summary" in a:
        i = a.index("--summary")
        summary = a[i + 1]
        del a[i:i + 2]
    mi = a.index("--models")
    dom, sm = a[mi + 1], a[mi + 2]
    gl_p, req_p, *texts = a[:mi]
    rows = list(csv.DictReader(open(gl_p, encoding="utf-8"), delimiter=";"))
    req = json.loads(Path(req_p).read_text(encoding="utf-8"))
    sents = [r["текст"] for r in req["вимоги_зацікавлених_сторін"] + req["системні_вимоги"]]
    for t in texts:
        sents += [s for s in re.split(r"[.\n;]", Path(t).read_text(encoding="utf-8")) if s.strip()]
    corpus = " ".join(sents).lower()
    text_stems = Counter(stem(w) for w in re.findall(W, corpus) if w not in STOP and len(w) > 3)
    all_stems = Counter(stem(w) for w in re.findall(W, corpus))
    noun_stems = Counter(stem(w) for w in re.findall(W, corpus)
                         if w not in STOP and len(w) > 3 and not is_verb(w) and not is_adj(w))
    issues, stats = [], Counter()

    def bad(code, term, msg):
        issues.append((code, term, msg))
        stats[code] += 1

    by_term = {r["термін"]: r for r in rows}
    for r in rows:
        t = r["термін"]
        miss = [k for k in ("вид", "визначення", "контекст", "джерело", "статус") if not r.get(k, "").strip()]
        if miss:
            bad("GR1", t, "missing fields: " + ", ".join(miss))
        d = r["визначення"].strip()
        dl = d.lower()
        first = (re.findall(W, dl) or [""])[0]
        if first in ("це", "коли", "якщо", "який", "яка", "яке") or dl.startswith("те, що") or \
                stem(first) in stems_of(t) and len(parts(t)) == 1:
            bad("GR2", t, f"the definition is not genus-differentia: \"{d[:50]}\"")
        dst = {stem(w) for w in re.findall(W, re.sub(r"«[^»]*»", "", dl))}
        if stems_of(t) and stems_of(t) <= dst:
            bad("GR3", t, "the term is defined through itself")
        for cat, rx in VAGUE.items():
            f = re.findall(r"(?<![\w])(?:" + rx + r")", dl)
            if f:
                bad("GR4", t, f"{CATEGORY.get(cat, cat)}: \"{', '.join(dict.fromkeys(f))}\"")
        for syn in filter(None, (s.strip().lower() for s in r["синоніми"].split(","))):
            n = len(re.findall(r"(?<![\w])" + re.escape(syn[:5]) + r"\w*", corpus))
            if n:
                bad("GR5", t, f"synonym \"{syn}\" occurs in the texts ({n} times) — replace with the term or "
                              f"check whether it really is a synonym")
        if not all(all_stems.get(s) for s in stems_of(t)) and not r["елемент_моделі"].strip():
            bad("GR7", t, "absent from the project texts and not linked to the model")
        if r["джерело"].strip().upper().startswith("LLM") or r["статус"].strip() == "запропоновано":
            bad("GR8", t, f"source \"{r['джерело']}\", status \"{r['статус']}\" — expert confirmation needed")
    # GR3 pairwise circularity
    for x in rows:
        for y in rows:
            if x["термін"] < y["термін"]:
                if stems_of(y["термін"]) <= {stem(w) for w in re.findall(W, x["визначення"].lower())} and \
                        stems_of(x["термін"]) <= {stem(w) for w in re.findall(W, y["визначення"].lower())}:
                    bad("GR3", f"{x['термін']} ↔ {y['термін']}", "terms are defined through each other")
    # GR6 coverage of models
    KIND = {"клас": "class", "атрибут": "attribute", "стан": "state", "подія": "event"}
    linked = {x.strip() for r in rows for x in r["елемент_моделі"].split(",") if x.strip()}
    for kind, name in load_model(dom, sm):
        ref = f"{kind}:{name}"
        if ref not in linked:
            bad("GR6", name, f"model {KIND[kind]} without a glossary term")
    # GR9 candidates
    gl_stems = set().union(*[stems_of(r["термін"]) for r in rows]) | \
        {stem(s.strip()) for r in rows for s in r["синоніми"].split(",") if s.strip()}
    gl4 = {s[:4] for s in gl_stems}
    cands = [(s, n) for s, n in noun_stems.most_common(80) if s not in gl_stems and s[:4] not in gl4 and n >= 6]
    print(f"Glossary: {Path(gl_p).name}; terms {len(rows)}; sentences in the texts {len(sents)}")
    for code in [f"GR{k}" for k in range(1, 9)]:
        rs = [(t, m) for c, t, m in issues if c == code]
        print(f"[{'yes' if not rs else 'NO '}] {code}: findings {len(rs)}")
        for t, m in rs:
            print(f"      {t}: {m}")
    print("[info] GR9 frequent stems of the texts outside the glossary (candidates, ≥ 6 uses): " +
          ", ".join(f"{s}… ({n})" for s, n in cands[:15]))
    print(f"Summary: findings {sum(stats.values())}")
    if summary:
        Path(summary).write_text(json.dumps({"terms": len(rows), "defects": dict(stats)}, ensure_ascii=False),
                                 encoding="utf-8")


if __name__ == "__main__":
    main()

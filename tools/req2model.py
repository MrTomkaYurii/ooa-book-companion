"""Rule-based (NLP heuristic) derivation of model elements from the case study requirements and comparison with the
reference models (section 4.4).

  python tools/req2model.py <input: I1|I2|I3> <requirements.json> <uc_specs.md> <stories.feature>
                            <domain.puml> <machine.puml> <use case diagram.puml>... [--json out] [--details]

FOR UKRAINIAN TEXT. The experiment of the book is run on UKRAINIAN texts, so the language rules below (stop words, verb and adjective
endings, trigger words) are deliberately Ukrainian, and so are the candidates it prints. Pass it the Ukrainian
inputs (the *-uk and frozen-uk folders under chapters/).

Inputs: I1 — texts of stakeholder and system requirements; I2 — I1 + steps of use case specifications;
I3 — I2 + user stories. Heuristics (after R. Abbott and Visual Narrator, without a morphological analyser):
  * actors — subjects of "When <X> …" sentences, "As <X>, I want", "allow <X>", subjects of scenario steps;
  * classes — noun-like words (not verbs, adjectives or function words) with frequency >= 3, reduced to a stem;
  * attributes — phrases "<adjective> <noun> <class noun in the genitive>" and "<noun> <class noun>";
  * events — triggers "When <actor> <verb> <object>", steps "<actor> <verb> …" and "within N min" -> after(N min);
  * use cases — "I want <verb> <object>", "allow <actor> <verb> <object>".
Comparison with the reference — by word stems (first 4–5 letters); metrics — precision, recall, F1.
"""
import json
import re
import sys
from pathlib import Path

W = r"[А-ЯІЇЄҐа-яіїєґʼ']+"
STOP = set("""і й та або а але що щоб як коли поки якщо то не ні на в у з із зі до від для по при про через після
протягом між без за над під лише одразу вже ще його її їх цей ця це ці той та те ті який яка яке які кожен кожна
кожне кожного усі всі усіх всіх один одна одне одного одній більше менше ніж не повинна повинен повинно система
системи систему вимога вимоги стан стані стану крок кроку сценарій сценарію розширення хоче хочу я ми він вона
воно вони мені моє моя моїх свій своє свою бути буде є було коду коді код""".split())
VERB_END = ("ти", "тися", "тись", "ить", "ать", "ять", "ує", "ює", "ає", "яє", "ить", "иться", "ться", "ла", "ли",
            "ло", "ив", "ав", "яв", "ув", "ено", "ано", "ено")
ADJ_END = ("ий", "ій", "ого", "ому", "ими", "их", "им", "ої", "ою", "ну", "ня", "ним", "ної", "ном")


def stem(w, n=5):
    w = w.lower().replace("'", "ʼ")
    return w[:n]


def is_verb(w):
    return w.lower().endswith(VERB_END) and len(w) > 4


def is_adj(w):
    lw = w.lower()
    return lw.endswith(("ий", "ій", "ого", "ому", "ими", "ої", "ою", "ним", "ної", "ном", "ну")) and len(w) > 4


def words(t):
    return re.findall(W, t)


def gold_models(dom, sm, ucs):
    classes, attrs, assoc, cur = [], [], [], None
    for line in Path(dom).read_text(encoding="utf-8").splitlines():
        h = re.match(r"\s*class\s+(\S+)\s*\{", line)
        if h and "<<" not in line:
            cur = h.group(1)
            classes.append(cur)
            continue
        if re.match(r"\s*(enum|class)\s", line):
            cur = None
            continue
        if line.strip() == "}":
            cur = None
        elif cur:
            a = re.match(r"\s*/?(" + W + r")\s*:", line)
            if a:
                attrs.append((cur, a.group(1)))
        r = re.match(r"\s*(\S+)\s+\"[^\"]*\"\s+[*o]?--[*o]?\s+\"[^\"]*\"\s+(\S+)", line)
        if r:
            assoc.append((r.group(1), r.group(2)))
    events = set()
    for line in Path(sm).read_text(encoding="utf-8").splitlines():
        t = re.match(r"\s*\S+\s*-->\s*\S+\s*:\s*([^/]+)", line)
        if t and t.group(1).strip():
            events.add(t.group(1).strip())
        d = re.search(r"defer\s*/\s*(\S+)", line)
        if d:
            events.add(d.group(1))
    actors, cases = set(), set()
    for f in ucs:
        for line in Path(f).read_text(encoding="utf-8").splitlines():
            a = re.match(r'\s*actor\s+"([^"]+)"', line)
            if a:
                actors.add(a.group(1).replace("\\n", " "))
            u = re.match(r'\s*usecase\s+"(UC\d+)\s+([^"]+?)(?:\\n--.*)?"', line)
            if u:
                cases.add(u.group(2).replace("\\n", " "))
    return {"актори": sorted(actors), "прецеденти": sorted(cases), "класи": classes,
            "атрибути": [f"{c}.{a}" for c, a in attrs], "асоціації": [f"{a}—{b}" for a, b in assoc],
            "події": sorted(events)}


def camel_parts(name):
    return [p for p in re.split(r"(?<=[а-яіїєґʼ])(?=[А-ЯІЇЄҐ])|[\s().]+", name) if p]


def sentences(kind, req, specs, stories):
    out = []
    for r in req["вимоги_зацікавлених_сторін"] + req["системні_вимоги"]:
        out.append(("вимога", r["текст"]))
    if kind in ("I2", "I3"):
        for ln in Path(specs).read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*\d+\.\s+(.*)", ln)
            if m:
                out.append(("крок", re.sub(r"[\[{][^\]}]*[\]}]", "", m.group(1))))
            elif re.match(r"^(\*|\d+)[а-я]\.\s+", ln):
                out.append(("розширення", re.sub(r"[\[{][^\]}]*[\]}]", "", ln.split(".", 1)[1])))
    if kind == "I3":
        for ln in Path(stories).read_text(encoding="utf-8").splitlines():
            s = ln.strip()
            if s.startswith("Як "):
                out.append(("історія", s))
    return out


def extract(sents, known_roles):
    actors, cases, events, freq, attrs = set(), set(), set(), {}, set()
    for kind, s in sents:
        ws = words(s)
        low = [w.lower() for w in ws]
        # actors and events from the triggers "When X verb object"
        for m in re.finditer(r"(?:^|,\s*)(?:Коли|коли)\s+([^,]+)", s):
            tk = words(m.group(1))
            if len(tk) < 2 or tk[0].lower() in STOP:
                continue
            n = 2 if is_adj(tk[0]) and len(tk) > 2 else 1
            subj, rest = tk[:n], tk[n:]
            if is_verb(subj[-1]):
                continue
            actors.add(" ".join(subj))
            if rest and is_verb(rest[0]):
                events.add(" ".join(subj + rest[:3]))
        if m := re.search(r"протягом\s+(\d+)\s+хв", s):
            events.add(f"after({m.group(1)} хв)")
        if kind == "історія":
            r = re.match(r"Як\s+(.+?),\s+я хочу,?\s+(?:щоб\s+)?(" + W + r")\s+(" + W + r")?", s)
            if r:
                actors.add(r.group(1))
                if is_verb(r.group(2)):
                    cases.add(f"{r.group(2)} {r.group(3) or ''}".strip())
        for m in re.finditer(r"дозволяти\s+(" + W + r")\s+(" + W + r")\s+(" + W + r")", s):
            actors.add(m.group(1))
            if is_verb(m.group(2)):
                cases.add(f"{m.group(2)} {m.group(3)}")
        if kind in ("крок", "розширення"):
            sw = s.split()
            if sw and sw[0] not in ("Система", "Сценарій") and len(sw) > 2:
                subj = " ".join(sw[:2]) if is_adj(sw[0]) or sw[1][0].islower() and not is_verb(sw[1]) else sw[0]
                subj = subj if not is_verb(subj.split()[-1]) else sw[0]
                actors.add(subj)
                vi = next((i for i, w in enumerate(sw) if is_verb(w)), None)
                if vi is not None:
                    events.add(" ".join(sw[:1] + sw[vi:vi + 3]))
        # classes and attributes
        for i, w in enumerate(ws):
            lw = w.lower()
            if lw in STOP or len(w) < 4 or is_verb(w) or is_adj(w) or w[0].isdigit():
                continue
            k = stem(w)
            freq[k] = freq.get(k, 0) + 1
            if i > 0 and is_adj(ws[i - 1]) and i + 1 < len(ws) and not is_verb(ws[i + 1]) \
                    and ws[i + 1].lower() not in STOP:
                attrs.add(f"{ws[i + 1]}.{ws[i - 1]} {w}")
    classes = {k for k, c in freq.items() if c >= 3}
    return {"актори": sorted(actors), "прецеденти": sorted(cases), "класи": sorted(classes),
            "атрибути": sorted(attrs), "події": sorted(events)}


def match(kind, cand, gold):
    """Returns the sets (relevant candidates, found reference elements)."""
    hit_c, hit_g = set(), set()
    for g in gold:
        if kind == "класи":
            gs = {stem(g)}
        elif kind == "атрибути":
            c, a = g.split(".")
            gs = {stem(c, 3)} | {stem(p, 3) for p in camel_parts(a)}
        elif kind == "події":
            gs = {stem(p, 4) for p in camel_parts(g) if not p[0].isdigit() and p not in ("after", "хв")} \
                if not g.startswith("after") else {g}
        else:
            gs = {stem(p, 4) for p in g.split() if len(p) > 2}
        for c in cand:
            if kind == "класи":
                cs = {c}
            elif kind == "події" and g.startswith("after"):
                cs = {c}
            elif kind == "атрибути":
                cs = {stem(p, 3) for p in re.split(r"[\s.]+", c) if len(p) > 2}
            else:
                cs = {stem(p, 4) for p in re.split(r"[\s.]+", c) if len(p) > 2}
            if gs and gs <= cs:
                hit_c.add(c)
                hit_g.add(g)
    return hit_c, hit_g


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    out_json = a[a.index("--json") + 1] if "--json" in a else None
    details = "--details" in a
    a = [x for i, x in enumerate(a) if x not in ("--json", "--details") and (i == 0 or a[i - 1] != "--json")]
    kind, req_p, spec_p, story_p, dom_p, sm_p, *uc_ps = a
    req = json.loads(Path(req_p).read_text(encoding="utf-8"))
    gold = gold_models(dom_p, sm_p, uc_ps)
    sents = sentences(kind, req, spec_p, story_p)
    cand = extract(sents, gold["актори"])
    res = {}
    print(f"Input {kind}: sentences {len(sents)}; reference: actors {len(gold['актори'])}, use cases "
          f"{len(gold['прецеденти'])}, classes {len(gold['класи'])}, attributes {len(gold['атрибути'])}, "
          f"events {len(gold['події'])}")
    print(f"{'element kind':<12} {'candidates':>10} {'relevant':>8} {'found':>9} {'precision':>9} {'recall':>8} {'F1':>6}")
    label = {"актори": "actors", "прецеденти": "use cases", "класи": "classes", "атрибути": "attributes", "події": "events"}
    for k in ("актори", "прецеденти", "класи", "атрибути", "події"):
        hc, hg = match(k, cand[k], gold[k])
        p = len(hc) / len(cand[k]) if cand[k] else 0.0
        r = len(hg) / len(gold[k]) if gold[k] else 0.0
        f = 2 * p * r / (p + r) if p + r else 0.0
        res[k] = {"кандидатів": len(cand[k]), "влучних": len(hc), "знайдено": len(hg), "еталон": len(gold[k]),
                  "точність": round(p, 3), "повнота": round(r, 3), "F1": round(f, 3)}
        fmt = lambda x: f"{x:.2f}"
        print(f"{label[k]:<12} {len(cand[k]):>10} {len(hc):>8} {len(hg):>4} of {len(gold[k]):<3} {fmt(p):>8} {fmt(r):>8} {fmt(f):>6}")
        if details:
            print("      missed: " + "; ".join(sorted(set(gold[k]) - hg)))
            print("      false candidates (up to 12): " + "; ".join(sorted(set(cand[k]) - hc)[:12]))
    if out_json:
        Path(out_json).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

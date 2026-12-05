"""Rule-based (NLP heuristic) derivation of model elements from the case study requirements and comparison with the
reference models (section 4.4).

  python tools/req2model.py <input: I1|I2|I3> <requirements.json> <uc_specs.md> <stories.feature>
                            <domain.puml> <machine.puml> <use case diagram.puml>... [--json out] [--details]

The language rules (stop words, verb and adjective endings, trigger words) are for ENGLISH text; the rules for
Ukrainian text are in req2model_uk.py.

Inputs: I1 — texts of stakeholder and system requirements; I2 — I1 + steps of use case specifications;
I3 — I2 + user stories. Heuristics (after R. Abbott and Visual Narrator, without a morphological analyser):
  * actors — subjects of "When <X> …" sentences, "As <X>, I want", "allow <X> to", subjects of scenario steps;
  * classes — noun-like words (not verbs, adjectives or function words) with frequency >= 3, reduced to a stem;
  * attributes — phrases "<adjective> <class noun> <noun>", "<class noun>'s <noun>" and "<noun> of the <class noun>";
  * events — triggers "When <actor> <verb> <object>", steps "<actor> <verb> …" and "within N min" -> after(N min);
  * use cases — "I want to <verb> <object>", "allow <actor> to <verb> <object>".
Comparison with the reference — by word stems (first 4–5 letters); metrics — precision, recall, F1.
"""
import json
import re
import sys
from pathlib import Path

W = r"[A-Za-z]+(?:-[A-Za-z]+)*"
STOP = set("""a an the and or but that which so as when while if then not no nor in on at to from of for by with without
into between before after during over under only also already yet its his her their this these those it they them
each every all one two several more less than must shall should can may will would does do did is are was were be been
being has have had system state states step steps scenario extension requirement wants want i my me we our who whom
whose how what where there here same other another again once until since because about per""".split())
ADJ = set("minimum maximum free new exact default total near nearest next first last".split())
ADJ_END = ("al", "ive", "ous", "ful", "able", "ible", "est", "ar")


def stem(w, n=5):
    return w.lower()[:n]


def is_verb(w):
    """A participle or gerund; present-tense forms are recognised only in the position after a subject."""
    return w.lower().endswith(("ed", "ing", "ize", "izes")) and len(w) > 4


def is_adj(w):
    lw = w.lower()
    return lw in ADJ or (lw.endswith(ADJ_END) and len(w) > 4)


def words(t):
    return re.findall(W, t)


def subject_verb(tokens):
    """Splits "<article> <subject> <verb>s <rest>": the verb is the first word in -s after the subject."""
    if tokens and tokens[0].lower() in ("a", "an", "the"):
        tokens = tokens[1:]
    for i in range(1, min(len(tokens), 4)):
        w = tokens[i].lower()
        if w in ("is", "does") or (w.endswith("s") and not w.endswith("ss") and len(w) > 3):
            return tokens[:i], tokens[i:]
    return [], tokens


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
            a = re.match(r"\s*/?(\w+)\s*:", line)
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
    return {"actors": sorted(actors), "use_cases": sorted(cases), "classes": classes,
            "attributes": [f"{c}.{a}" for c, a in attrs], "associations": [f"{a}—{b}" for a, b in assoc],
            "events": sorted(events)}


def camel_parts(name):
    return [p for p in re.split(r"(?<=[a-z])(?=[A-Z])|[\s().]+", name) if p]


def sentences(kind, req, specs, stories):
    out = []
    for r in req["stakeholder_requirements"] + req["system_requirements"]:
        out.append(("requirement", r["text"]))
    if kind in ("I2", "I3"):
        for ln in Path(specs).read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*\d+\.\s+(.*)", ln)
            if m:
                out.append(("step", re.sub(r"[\[{][^\]}]*[\]}]", "", m.group(1))))
            elif re.match(r"^(\*|\d+)[a-z]\.\s+", ln):
                out.append(("extension", re.sub(r"[\[{][^\]}]*[\]}]", "", ln.split(".", 1)[1])))
    if kind == "I3":
        for ln in Path(stories).read_text(encoding="utf-8").splitlines():
            s = ln.strip()
            if s.startswith("As "):
                out.append(("story", s))
    return out


def use_case(verb_and_rest):
    ws = [w for w in words(verb_and_rest) if w.lower() not in ("a", "an", "the")]
    return " ".join(ws[:2])


def extract(sents, known_roles):
    actors, cases, events, freq, attrs = set(), set(), set(), {}, set()
    for kind, s in sents:
        ws = words(s)
        # actors and events from the triggers "When X verb object"
        for m in re.finditer(r"(?:^|,\s*)(?:When|when)\s+([^,]+)", s):
            subj, rest = subject_verb(words(m.group(1)))
            if not subj or subj[0].lower() in STOP - {"system"}:
                continue
            actors.add(" ".join(subj))
            events.add(" ".join(subj + rest[:3]))
        for m in re.finditer(r"(?:within|after)\s*\(?\s*(\d+)\s*min", s):
            events.add(f"after({m.group(1)} min)")
        if kind == "story":
            r = re.match(r"As\s+(?:a|an)\s+(.+?),\s+I want\s+(?:to\s+)?(.*?)(?:,|\.|$)", s)
            if r:
                actors.add(r.group(1))
                if " to " not in f" {r.group(2)} " and not r.group(2).startswith(("a ", "an ", "the ")):
                    cases.add(use_case(r.group(2)))
        for m in re.finditer(r"allow\s+(?:only\s+)?(?:the\s+)?(.+?)\s+to\s+(.*?)(?:,|\.|$)", s):
            actors.add(m.group(1))
            cases.add(use_case(m.group(2)))
        if kind in ("step", "extension"):
            subj, rest = subject_verb(s.split())
            if subj and subj[0] not in ("system", "System", "scenario", "Scenario", "There"):
                actors.add(" ".join(subj))
                events.add(" ".join(subj + words(" ".join(rest))[:3]))
        # classes and attributes
        for w in ws:
            lw = w.lower()
            if lw in STOP or len(w) < 4 or is_verb(w) or is_adj(w) or lw.endswith("ly"):
                continue
            k = stem(w)
            freq[k] = freq.get(k, 0) + 1

        def noun(w):
            return w.lower() not in STOP and len(w) > 2 and not is_verb(w) and not is_adj(w)

        for i in range(len(ws) - 2):
            if is_adj(ws[i]) and noun(ws[i + 1]) and noun(ws[i + 2]):
                attrs.add(f"{ws[i + 1]}.{ws[i]} {ws[i + 2]}")
        for m in re.finditer(r"(\w+)'s\s+(\w+)(?:\s+(\w+))?", s):
            tail = [w for w in m.group(2, 3) if w and w.lower() not in STOP]
            if tail:
                attrs.add(f"{m.group(1)}.{' '.join(tail)}")
        for m in re.finditer(r"(\w+)\s+of\s+(?:the|an?)\s+(\w+)", s):
            if noun(m.group(1)) and noun(m.group(2)):
                attrs.add(f"{m.group(2)}.{m.group(1)}")
    classes = {k for k, c in freq.items() if c >= 3}
    return {"actors": sorted(actors), "use_cases": sorted(cases), "classes": sorted(classes),
            "attributes": sorted(attrs), "events": sorted(events)}


def match(kind, cand, gold):
    """Returns the sets (relevant candidates, found reference elements)."""
    hit_c, hit_g = set(), set()
    for g in gold:
        if kind == "classes":
            gs = {stem(g)}
        elif kind == "attributes":
            c, a = g.split(".")
            gs = {stem(c, 3)} | {stem(p, 3) for p in camel_parts(a)}
        elif kind == "events":
            gs = {stem(p, 4) for p in camel_parts(g) if not p[0].isdigit() and len(p) > 2} \
                if not g.startswith("after") else {g}
        else:
            gs = {stem(p, 4) for p in g.split() if len(p) > 2}
        for c in cand:
            if kind == "classes":
                cs = {c}
            elif kind == "events" and g.startswith("after"):
                cs = {c}
            elif kind == "attributes":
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
    cand = extract(sents, gold["actors"])
    res = {}
    print(f"Input {kind}: sentences {len(sents)}; reference: actors {len(gold['actors'])}, use cases "
          f"{len(gold['use_cases'])}, classes {len(gold['classes'])}, attributes {len(gold['attributes'])}, "
          f"events {len(gold['events'])}")
    print(f"{'element kind':<12} {'candidates':>10} {'relevant':>8} {'found':>9} {'precision':>9} {'recall':>8} {'F1':>6}")
    for k in ("actors", "use_cases", "classes", "attributes", "events"):
        hc, hg = match(k, cand[k], gold[k])
        p = len(hc) / len(cand[k]) if cand[k] else 0.0
        r = len(hg) / len(gold[k]) if gold[k] else 0.0
        f = 2 * p * r / (p + r) if p + r else 0.0
        res[k] = {"candidates": len(cand[k]), "relevant": len(hc), "found": len(hg), "reference": len(gold[k]),
                  "precision": round(p, 3), "recall": round(r, 3), "F1": round(f, 3)}
        fmt = lambda x: f"{x:.2f}"
        print(f"{k.replace("_", " "):<12} {len(cand[k]):>10} {len(hc):>8} {len(hg):>4} of {len(gold[k]):<3} {fmt(p):>8} {fmt(r):>8} {fmt(f):>6}")
        if details:
            print("      missed: " + "; ".join(sorted(set(gold[k]) - hg)))
            print("      false candidates (up to 12): " + "; ".join(sorted(set(cand[k]) - hc)[:12]))
    if out_json:
        Path(out_json).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

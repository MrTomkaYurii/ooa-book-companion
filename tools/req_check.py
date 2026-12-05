"""Checks a requirements specification against ISO/IEC/IEEE 29148:2018 criteria and its links to the OOA models (section 4.1).

  python tools/req_check.py <requirements.json> [--summary <out.json>]

Checks the system requirements:
 (1) attributes (type, parent requirement, priority, rationale, verification method);
 (2) language criteria: vague terms by the categories of 29148;
 (3) wording: subject "the system", modality "shall", negation, EARS template;
 (4) singularity: one requirement expresses one capability;
 (5) measurability of quality requirements;
 (6) tracing to OOA models: use cases, classes, attributes, states, transitions, events, OCL, C4, ADR;
 (7) consistency with the state machine (state names in the text, after(...) time events);
 (8) the requirement set: uniqueness, parents, coverage of stakeholders and use cases.
Defect codes RR1–RR10 follow the typology of table 4.13.
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

W = r"[\w']"
VAGUE = {
    "superlative": r"best\b|fastest\b|maximum\b|optimal\w*",
    "subjective judgement": r"convenient\w*|intuitive\w*|user-friendly|efficient\w*|flexible\b|modern\b|high\b",
    "vague adverbs and adjectives": r"quick\w*|fast\b|timely\b|sufficient\w*|significant\w*|substantial\w*|"
                                    r"proper\w*|appropriate\b(?! action)|usually\b|as a rule|almost always|some\b",
    "open-ended list": r"etc\b\.?|and so on|and the like|including but not limited to",
    "loophole": r"if possible|where possible|as needed|where appropriate|if necessary",
    "comparison without a reference": r"better\b|faster\b|more (?!than\b)\w+",
    "pronoun without an antecedent": r"^(?:he|she|it|they|this|these)\b",
}
SUBJ = r"(?:the system|the platform|the \w+ service)"
MODAL = r"shall"
EARS = [("event-driven (When…)", r"^when .+?, (?=" + SUBJ + ")"), ("state-driven (While…)", r"^while .+?, (?=" + SUBJ + ")"),
        ("unwanted behaviour (If…, then…)", r"^if .+?, then (?=" + SUBJ + ")"),
        ("optional (Where…)", r"^where .+?, (?=" + SUBJ + ")")]
VERB = (r"(?:allow|reject|show|cancel|assign|notify|refund|move|record|credit|process|build|measure|send|pass|"
        r"defer|provide|ensure|store|calculate|place|pay)\b")
NONSINGULAR = re.compile(r"\b" + VERB + r"(?:\s+[\w'\"]+){0,5}?\s+(?:and|or)\s+(?:[\w'\"]+\s+){0,2}?" + VERB)
TYPES = {"functional", "quality", "constraint", "interface"}
PRIOR = {"must", "should", "could", "won't"}
VERIF = {"test", "analysis", "inspection", "demonstration"}
NEED = ["type", "parent", "priority", "rationale", "verification"]


def load_models(spec, base):
    m = spec["models"]
    dom = (base / m["domain"]).read_text(encoding="utf-8")
    classes, attrs, cur = set(), set(), None
    for line in dom.splitlines():
        h = re.match(r"\s*(?:abstract\s+)?(?:class|enum)\s+(\S+)", line)
        if h:
            cur = h.group(1)
            classes.add(cur)
            continue
        if line.strip() == "}":
            cur = None
        elif cur:
            a = re.match(r"\s*/?(" + W + r"+)\s*:", line)
            if a:
                attrs.add(f"{cur}.{a.group(1)}")
    sm = (base / m["state_machine"]).read_text(encoding="utf-8")
    states, trans, events = set(), {}, set()
    for line in sm.splitlines():
        s = re.match(r"\s*state\s+(" + W + r"+)", line)
        if s:
            states.add(s.group(1))
            d = re.search(r"defer\s*/\s*(" + W + r"+)", line)
            if d:
                events.add(d.group(1))
        t = re.match(r"\s*(\S+)\s*-->\s*(\S+)\s*(?::\s*(.*))?$", line)
        if t:
            a, b, lab = t.group(1), t.group(2), (t.group(3) or "").strip()
            states.update(x for x in (a, b) if x != "[*]")
            trans[f"{a}->{b}"] = trans.get(f"{a}->{b}", []) + [lab]
            ev = lab.split("/")[0].strip()
            if ev and not ev.startswith("after"):
                events.add(ev)
    ocl = set(re.findall(r"\b(?:inv|def)\s+(" + W + r"+)\s*:", (base / m["ocl"]).read_text(encoding="utf-8")))
    c4 = set()
    for p in m["c4"]:
        c4 |= set(re.findall(r"^\s*\w+\(\s*(\w+)\s*,", (base / p).read_text(encoding="utf-8"), re.M))
    adr = {f.name[:4] for f in (base / m["adr"]).glob("*.md")}
    return {"uc": set(m["use_cases"]), "class": classes, "attribute": attrs, "state": states,
            "transition": set(trans), "event": events, "ocl": ocl, "c4": c4, "adr": adr}, trans


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    path = Path(sys.argv[1])
    summary = sys.argv[sys.argv.index("--summary") + 1] if "--summary" in sys.argv else None
    spec = json.loads(path.read_text(encoding="utf-8"))
    models, trans = load_models(spec, path.parent)
    reqs = spec["system_requirements"]
    szs = {r["id"]: r for r in spec["stakeholder_requirements"]}
    issues = defaultdict(list)          # id -> [(code, text)]
    stats = Counter()

    def bad(rid, code, text):
        issues[rid].append((code, text))
        stats[code] += 1

    print(f"Specification: {spec['specification']}, version {spec['version']}")
    print(f"System requirements {len(reqs)}, stakeholder requirements {len(szs)}; "
          f"model elements: classifiers {len(models['class'])}, attributes {len(models['attribute'])}, "
          f"states {len(models['state'])}, transitions {len(models['transition'])}, events {len(models['event'])}, "
          f"OCL constraints {len(models['ocl'])}")
    sections = [("1. Requirement attributes", []), ("2. Language criteria (vague terms)", []),
                ("3. Wording and template", []), ("4. Singularity", []), ("5. Measurability of quality requirements", []),
                ("6. Traceability to the OOA models", []), ("7. Consistency with the state machine", [])]
    patterns = Counter()
    for r in reqs:
        rid, t = r["id"], r["text"]
        low = t.lower()
        # 1. Attributes
        miss = [k for k in NEED if not str(r.get(k, "")).strip()]
        wrong = [k for k, ok in (("type", r.get("type") in TYPES), ("priority", r.get("priority") in PRIOR),
                                 ("verification", r.get("verification") in VERIF)) if r.get(k) and not ok]
        if miss or wrong:
            bad(rid, "RR7", "missing attributes: " + ", ".join(miss + [w + " (value not allowed)" for w in wrong]))
            sections[0][1].append(rid)
        # 2. Language
        for cat, rx in VAGUE.items():
            found = re.findall(r"(?<![\w])(?:" + rx + r")", low)
            if found:
                bad(rid, "RR1", f"{cat}: \"{', '.join(dict.fromkeys(found))}\"")
                sections[1][1].append(rid)
        # 3. Wording
        lead = next((n for n, rx in EARS if re.match(rx, low)), "ubiquitous")
        core = low
        for _, rx in EARS:
            core = re.sub(rx, "", core, count=1)
        if re.search(r"\bshall not\b", low):
            bad(rid, "RR4", "negation: the requirement says what not to do")
            sections[2][1].append(rid)
        elif re.match(SUBJ + r"\s+" + MODAL + r"\b", core):
            patterns[lead] += 1
        elif re.search(r"\b(?:may|can|should|will)\b", low):
            bad(rid, "RR2", "weak modality or the subject is not \"the system\": \"" + " ".join(t.split()[:4]) + "…\"")
            sections[2][1].append(rid)
        else:
            bad(rid, "RR5", "hidden subject (passive) — template not recognised")
            sections[2][1].append(rid)
        # 4. Singularity
        m = NONSINGULAR.search(low)
        if m or len(re.findall(r"\bshall\b", low)) > 1:
            bad(rid, "RR3", f"several actions in one requirement: \"{m.group(0) if m else 'shall … shall'}\"")
            sections[3][1].append(rid)
        # 5. Measurability
        if r.get("type") == "quality" and not re.search(r"\d", t):
            bad(rid, "RR6", "quality requirement without a numeric criterion")
            sections[4][1].append(rid)
        # 6. Tracing
        tr = r.get("trace", [])
        if not tr:
            bad(rid, "RR8", "no trace to the models")
            sections[5][1].append(rid)
        for ref in tr:
            kind, _, name = ref.partition(":")
            if name not in models.get(kind, set()):
                bad(rid, "RR8", f"reference to a non-existent element \"{ref}\"")
                sections[5][1].append(rid)
        # 7. Consistency with the state machine
        uses_sm = any(x.split(":")[0] in ("state", "transition", "event") for x in tr)
        if uses_sm:
            for q in re.findall(r'"([^"]+)"', t):
                if q not in models["state"]:
                    bad(rid, "RR9", f"state \"{q}\" is absent from the state machine")
                    sections[6][1].append(rid)
            for ref in tr:
                if ref.startswith("transition:"):
                    for lab in trans.get(ref[11:], []):
                        a = re.match(r"after\((.+?)\)", lab)
                        if a and re.search(r"\d+\s*(?:min|s|h)\b", t) and a.group(1) not in t:
                            bad(rid, "RR9", f"the time in the text differs from the state machine: after({a.group(1)})")
                            sections[6][1].append(rid)
    for title, ids in sections:
        print(title)
        ids = list(dict.fromkeys(ids))
        print(f"   [{'yes' if not ids else 'NO '}] without findings {len(reqs) - len(ids)} of {len(reqs)}")
        for rid in ids:
            for code, text in issues[rid]:
                if (title[0] == "1" and code == "RR7") or (title[0] == "2" and code == "RR1") or \
                   (title[0] == "3" and code in ("RR2", "RR4", "RR5")) or (title[0] == "4" and code == "RR3") or \
                   (title[0] == "5" and code == "RR6") or (title[0] == "6" and code == "RR8") or \
                   (title[0] == "7" and code == "RR9"):
                    print(f"         {rid} {code}: {text}")
        if title[0] == "3":
            print("   recognised EARS patterns: " + "; ".join(f"{k} — {v}" for k, v in patterns.most_common()))

    print("8. Requirement set")
    ids = [r["id"] for r in reqs]
    set_issues = []
    dup = [i for i, c in Counter(ids).items() if c > 1]
    if dup:
        set_issues.append(f"duplicate identifiers: {', '.join(dup)}")
    for r in reqs:
        p = r.get("parent")
        if p and p not in szs:
            set_issues.append(f"{r['id']}: parent requirement {p} does not exist")
    children = Counter(r.get("parent") for r in reqs)
    orphan = [s for s in szs if children[s] == 0]
    if orphan:
        set_issues.append(f"stakeholder requirements without system requirements: {', '.join(orphan)}")
    covered_st = {s["source"] for s in szs.values()} |         {g["owner"] for g in spec["business_goals"].values() if isinstance(g, dict) and g.get("owner")}
    silent = [f"{k} {v}" for k, v in spec["stakeholders"].items() if k not in covered_st]
    if silent:
        set_issues.append(f"stakeholders without requirements: {', '.join(silent)}")
    ucs = {x[3:] for r in reqs for x in r.get("trace", []) if x.startswith("uc:")}
    unc = sorted(models["uc"] - ucs)
    if unc:
        set_issues.append(f"use cases without system requirements: {', '.join(unc)}")
    texts = Counter(r["text"].strip().lower() for r in reqs)
    if any(c > 1 for c in texts.values()):
        set_issues.append("duplicate requirement texts")
    for s in set_issues:
        stats["RR10"] += 1
    print(f"   [{'yes' if not set_issues else 'NO '}] gaps and violations of the set: {len(set_issues)}")
    for s in set_issues:
        print(f"         RR10: {s}")

    print("9. Backward traceability of the state machine (informative)")
    refs = {x for r in reqs for x in r.get("trace", [])}
    free = sorted(t for t in models["transition"] if "[*]" not in t and f"transition:{t}" not in refs)
    print(f"   [info] transitions without any requirement: {len(free)} of "
          f"{sum(1 for t in models['transition'] if '[*]' not in t)}" + (f" ({', '.join(free)})" if free else ""))

    clean = [r["id"] for r in reqs if not issues[r["id"]]]
    print(f"Summary: requirements without findings {len(clean)} of {len(reqs)}; findings {sum(stats.values())}; "
          + ", ".join(f"{k} — {v}" for k, v in sorted(stats.items(), key=lambda x: int(x[0][2:]))))
    if summary:
        Path(summary).write_text(json.dumps({"version": spec["version"], "requirements": len(reqs), "without_findings": len(clean),
                                             "defects": dict(stats)}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

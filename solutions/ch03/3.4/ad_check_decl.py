"""Exercise 3.4-4. Declarative correspondence rules between views instead of the hard-coded C1–C3.

  python solutions/ch03/3.4/ad_check_decl.py <ad.json>

Sections 1–3 and 5 are run by tools/ad_check.py; section 4 consists of rules from ad.json of two kinds:
  "elements"    — every element of the source (selected by a regular expression or C4 kinds), after its name is
                  transformed (template, replacements), is among the elements of the target; an exception is allowed
                  only with a reference to an ADR that exists, has status "accepted" and names the element;
  "event flow"  — every event of the context map has a publisher → broker → subscriber path on the container
                  diagram, with the event name on both relationships.
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from ad_check import c4_elements  # noqa: E402

REL_LABEL = re.compile(r'^\s*Rel\w*\(\s*(\w+)\s*,\s*(\w+)\s*,\s*"([^"]*)"')


def select(path, how):
    text = path.read_text(encoding="utf-8")
    if "regex" in how:
        return re.findall(how["regex"], text, re.M)
    return [e["name"] for e in c4_elements(path)[0].values() if e["kind"] in how["c4"]]


def adr_justifies(adr_dir, number, element):
    for f in adr_dir.glob(f"{number}-*.md"):
        t = f.read_text(encoding="utf-8")
        return bool(re.search(r"^Status:\s*accepted", t, re.M)) and element in t
    return False


def rule_elements(base, ad, r):
    source = select(base / r["source"], r["select"])
    target = set(select(base / r["target"], r["select_target"]))
    missing, excused, bad_excuse = [], [], []
    for name in source:
        wanted = r.get("template", "{}").format(r.get("replacements", {}).get(name, name))
        if wanted in target:
            continue
        adr = r.get("exceptions", {}).get(name)
        if adr and adr_justifies(base / ad["decisions"], adr, name):
            excused.append(f"{name} (ADR-{adr})")
        elif adr:
            bad_excuse.append(f"{name}: ADR-{adr} does not exist, is not accepted or does not name the element")
        else:
            missing.append(name)
    details = f"source elements {len(source)}, without a counterpart: {', '.join(missing) or 'none'}"
    if excused:
        details += f"; exceptions by decisions: {', '.join(excused)}"
    if bad_excuse:
        details += f"; INVALID exceptions: {'; '.join(bad_excuse)}"
    ok = bool(source) and not missing and not bad_excuse
    return ok, details, []


def rule_events(base, ad, r):
    text = (base / r["source"]).read_text(encoding="utf-8")
    alias = {m.group(2): m.group(1) for m in re.finditer(r'^component\s+"([^"\\]+)[^"]*"\s+as\s+(\w+)', text, re.M)}
    # in the context map D ..> U : "event X" means the upstream context U publishes, the downstream D subscribes
    events = [(m.group(3), alias[m.group(2)], alias[m.group(1)])
              for m in re.finditer(r'^(\w+)\s+\.\.>\s+(\w+)\s*:.*?event\s+(\w+)', text, re.M)]
    els, _ = c4_elements(base / r["target"])
    ids = {e["name"]: k for k, e in els.items()}
    rels = [m.groups() for m in map(REL_LABEL.match, (base / r["target"]).read_text(encoding="utf-8").splitlines()) if m]
    broker = ids[r["broker"]]
    lines = []
    for event, publisher, subscriber in events:
        pub, sub = (ids.get(r["template"].format(x)) for x in (publisher, subscriber))
        publishers = [els[a]["name"] for a, b, lab in rels if b == broker and event in lab]
        to_sub = [lab for a, b, lab in rels if a == broker and b == sub]
        faults = []
        if not any(a == pub and b == broker and event in lab for a, b, lab in rels):
            faults.append(f"no «{publisher} → broker» with the event name"
                          + (f" (it is published instead by {', '.join(publishers)})" if publishers else ""))
        if not to_sub:
            faults.append(f"no relationship «broker → {subscriber}»")
        elif not any(event in lab for lab in to_sub):
            faults.append(f"the relationship «broker → {subscriber}» does not name the event («{to_sub[0]}»)")
        lines.append((event, publisher, subscriber, faults))
    ok = bool(lines) and not any(f for *_x, f in lines)
    detail = [f"{e}: {p} → {s}: " + ("; ".join(f) if f else "path exists") for e, p, s, f in lines]
    return ok, f"events in the context map {len(lines)}, with nonconformities {sum(bool(x[3]) for x in lines)}", detail


def main(path):
    base = path.parent
    ad = json.loads(path.read_text(encoding="utf-8"))
    # sections 1–3 and 5: the book's tool with an empty list of correspondences
    stripped = base / "_no_rules.json"
    stripped.write_text(json.dumps(dict(ad, correspondences=[]), ensure_ascii=False), encoding="utf-8")
    try:
        out = subprocess.run([sys.executable, str(ROOT / "tools/ad_check.py"), str(stripped)],
                             capture_output=True, encoding="utf-8").stdout.rstrip().splitlines()
    finally:
        stripped.unlink()
    print("\n".join(out[:-1]))
    base_problems = int(out[-1].split()[-1])
    print("4d. Declarative correspondences")
    failed = 0
    for r in ad["correspondences"]:
        ok, text, detail = {"elements": rule_elements, "event flow": rule_events}[r["kind"]](base, ad, r)
        failed += not ok
        print(f"   [{'yes' if ok else 'NO '}] {r['name']}: {text}")
        for d in detail:
            print(f"         {d}")
    print(f"Total: checks with nonconformities {base_problems + failed}")
    return base_problems + failed


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(1 if main(Path(sys.argv[1])) else 0)

"""Exercise 7.4-4. Extending rule GE10 with other non-standard constructs.

Candidate rules (each a regular expression over the answer text; the Eclipse OCL engine does not reject them):
  GE10a  `=>` instead of `implies` (anywhere, including the body of an iterator);
  GE10b  `matches` with double escaping (`\\\\d`): in an OCL string this is the literal `\\d`, not a digit class;
  GE10c  the chain `a = b = c` without brackets on one level.
The script calls no model: it takes the saved contents of `runs/` of section 7.4. For every answer it shows
whether a new rule fired and what the verdict of the snapshot oracle was: "equivalent" would mean a false alarm.
"""
import collections
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
P74 = ROOT / "chapters/ch07/code/p74"
sys.path.insert(0, str(P74))
import ocl_llm as L  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

STR = re.compile(r"'(?:[^'\\]|\\.)*'")


def strip_strings(t):
    return STR.sub("'…'", t)


def g10a(t):
    return bool(re.search(r"(?<![<>=!])=>", strip_strings(t)))


def g10b(t):
    return any("\\\\" in s for s in STR.findall(t) if "matches" in t)


def g10c(t):
    """Two `=` operations on one bracket level without a logical connective between them."""
    s = strip_strings(t)
    s = re.sub(r"<>|>=|<=", " ", s)
    stack, cur = [0], [0]          # counter of "=" on the current level since the last connective
    toks = re.finditer(r"\(|\)|\band\b|\bor\b|\bimplies\b|\bxor\b|\bif\b|\bthen\b|\belse\b|\bendif\b|\bin\b|,|\||=", s)
    cnt = [0]
    for m in toks:
        x = m.group(0)
        if x == "(":
            stack.append(cnt[-1]); cnt.append(0)
        elif x == ")":
            cnt.pop() if len(cnt) > 1 else None
            if stack:
                stack.pop()
        elif x == "=":
            cnt[-1] += 1
            if cnt[-1] > 1:
                return True
        else:
            cnt[-1] = 0
    return False


RULES = {"GE10a `=>`": g10a, "GE10b matches \\\\": g10b, "GE10c a = b = c": g10c}


def main():
    confs = sorted(p.stem for p in (P74 / "runs").glob("*.jsonl") if not p.stem.startswith("_"))
    total = collections.Counter()
    hits = collections.defaultdict(list)
    for conf in confs:
        rows = L.evaluate(conf)
        for r in rows:
            total["answers"] += 1
            if r["valid"]:
                total["valid"] += 1
            for name, f in RULES.items():
                if f(r["ocl"]):
                    hits[name].append((conf, r["id"], r["valid"], r["verdict"], r["ocl"]))
    print(f"Configurations: {len(confs)}; answers {total['answers']}; valid {total['valid']}\n")
    for name in RULES:
        h = hits[name]
        valid = [x for x in h if x[2]]
        print(f"=== {name}: matches in all answers {len(h)}; valid among them {len(valid)}")
        print("    verdicts of the valid ones:", dict(collections.Counter(x[3] for x in valid)))
        for conf, tid, ok, v, text in h[:8]:
            print(f"    {conf:8} {tid:4} valid={ok!s:5} {v:14} {text[:200]!r}")
        print()
    changed = {(c, t) for n in RULES for c, t, ok, v, _ in hits[n] if ok}
    print(f"Answers whose verdict at least one new rule would change (valid -> invalid): {len(changed)}")
    good = {(c, t) for n in RULES for c, t, ok, v, _ in hits[n] if ok and v == 'equivalent'}
    print(f"Equivalent to the reference among them (false alarms): {len(good)}")


main()

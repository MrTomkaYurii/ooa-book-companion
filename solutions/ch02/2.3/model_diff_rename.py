"""Exercise 2.3-2. model_diff.py with rename detection.

  python solutions/ch02/2.3/model_diff_rename.py <old.puml> <new.puml>

Two mechanisms:
  1) an explicit annotation in the new model version, a PlantUML comment
        ' @rename Merchant.minimumAmount -> Merchant.minimumOrderAmount
        ' @rename Courier -> DeliveryCourier
     The "removed + added" pair is replaced by one MIGRATION change ("renamed"):
     the data is preserved, but code and schema need migration;
  2) a heuristic for unannotated changes: a removed and an added attribute of the same class with the same type
     and multiplicity and similar names (difflib ≥ 0.6), or a removed and an added classifier with ≥ 70 % common
     attributes. The heuristic only HINTS: the level stays BREAKING and the text gets
     "probably renamed … — confirm with an @rename annotation". So it cannot hide a real removal
     (a false positive would be more dangerous than a false negative).
Exit code: 0 — no breaking changes, 1 — there are breaking changes.
"""
import difflib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import model_diff as md  # noqa: E402

RENAME_RE = re.compile(r"^\s*'\s*@rename\s+(\S+)\s*->\s*(\S+)\s*$", re.M)


def similar(a, b, threshold=0.6):
    return difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio() >= threshold


def diff_with_renames(old_path, new_path):
    explicit = dict(RENAME_RE.findall(Path(new_path).read_text(encoding="utf-8")))
    k1, a1, _, s1 = md.model(old_path)
    k2, a2, _, s2 = md.model(new_path)
    raw = md.diff(old_path, new_path)
    out, used = [], set()

    # classifier renames: explicit or by common attributes
    removed_c = sorted(k1.keys() - k2.keys())
    added_c = sorted(k2.keys() - k1.keys())
    class_pairs = {}
    for old in removed_c:
        if old in explicit and explicit[old] in added_c:
            class_pairs[old] = (explicit[old], True)
            continue
        attrs_old = {n for c, n in a1 if c == old}
        for new in added_c:
            attrs_new = {n for c, n in a2 if c == new}
            if attrs_old and len(attrs_old & attrs_new) / len(attrs_old | attrs_new) >= 0.7:
                class_pairs[old] = (new, False)
                break
    for old, (new, is_explicit) in class_pairs.items():
        used |= {f"removed classifier {old}", f"added classifier {new} "}
        if is_explicit:
            out.append(("MIGRATION", f"renamed classifier {old} → {new} (@rename)"))
        else:
            out.append(("BREAKING", f"removed classifier {old} — probably renamed to {new} "
                                     f"(common attributes ≥ 70 %); confirm with an @rename annotation"))

    # associations changed only because an end class was renamed
    replacement = {o: n for o, (n, _) in class_pairs.items()}
    for (l, r, name) in s1.keys() - s2.keys():
        mapped = (replacement.get(l, l), replacement.get(r, r), name)
        if mapped == (l, r, name) or mapped not in s2:
            continue
        is_explicit = any(class_pairs[x][1] for x in (l, r) if x in class_pairs)
        used.add(f"removed association {l} — {r} : {name}")
        if is_explicit:
            used.add(f'added association {mapped[0]} "')
            if s1[(l, r, name)] != s2[mapped]:
                out.append(("MIGRATION", f"association '{name}': multiplicities {s1[(l, r, name)]} → {s2[mapped]}"))
        else:
            out.append(("BREAKING", f"removed association {l} — {r} : {name} — result of a probable "
                                     f"class rename ({mapped[0]} — {mapped[1]})"))

    # attribute renames in classes present in both versions
    removed_a = [k for k in a1.keys() - a2.keys() if k[0] in k2]
    added_a = [k for k in a2.keys() - a1.keys() if k[0] in k1]
    for (c, old) in sorted(removed_a):
        new_key = explicit.get(f"{c}.{old}")
        if new_key and tuple(new_key.split(".", 1)) in added_a:
            n = new_key.split(".", 1)[1]
            used |= {f"{c}: removed attribute {old}", f"{c}: added attribute {n} "}
            type_changed = a1[(c, old)][0] != a2[(c, n)][0]
            out.append(("MIGRATION", f"{c}: renamed attribute {old} → {n} (@rename)"
                        + (f"; type {a1[(c, old)][0]} → {a2[(c, n)][0]}" if type_changed else "")))
            continue
        candidates = [n for (c2, n) in added_a if c2 == c and a2[(c, n)] == a1[(c, old)] and similar(old, n)]
        if candidates:
            used.add(f"{c}: removed attribute {old}")
            out.append(("BREAKING", f"{c}: removed attribute {old} — probably renamed to {candidates[0]} "
                                     f"(same type and multiplicity, similar name); confirm with an @rename annotation"))
    for lvl, text in raw:
        if any(text.startswith(u) or text == u.strip() for u in used):
            continue
        out.append((lvl, text))
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    old, new = sys.argv[1], sys.argv[2]
    changes = diff_with_renames(old, new)
    print(f"Model comparison: {Path(old).name} → {Path(new).name}")
    for lvl, text in changes:
        print(f"  [{lvl:<9}] {text}")
    counts = {lvl: sum(1 for x, _ in changes if x == lvl) for lvl in ("COMPATIBLE", "MIGRATION", "BREAKING")}
    print("Summary: " + "; ".join(f"{k.lower()} — {v}" for k, v in counts.items()))
    return 1 if counts["BREAKING"] else 0


if __name__ == "__main__":
    sys.exit(main())

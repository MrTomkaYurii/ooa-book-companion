"""Exercise 1.3-5. The automated items (A) of the checklist of 1.3.6 for Java and Python implementations.

  python solutions/ch01/1.3/checklist_13.py <file.java|file.py> [...]

Items 2, 5, 6, 9 are checked (heuristically, by the text of the code); item 7 (tsc/mypy) is a separate build step,
items (J) are for a reviewer. Calibration: the reference implementations of p13 must pass all checks.
"""
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")


def class_body(code: str, name: str) -> str:
    """Text from the class declaration to the next top-level declaration (enough for heuristics)."""
    m = re.search(rf"^(?:[\w ]*?)(?:class|record|interface)\s+{name}\b.*$", code, re.M)
    if not m:
        return ""
    end = re.search(r"^(?:[\w@][\w@ ]*?)?(?:class|record|interface|enum|def|type)\s+\w", code[m.end():], re.M)
    return code[m.start(): m.end() + (end.start() if end else len(code))]


def java(code: str) -> dict[str, tuple[bool, str]]:
    res = {}
    res["2 Money by value"] = (bool(re.search(r"\brecord\s+Money\b", code)) or "equals(" in class_body(code, "Money"),
                                 "record or own equals")
    sealed = re.search(r"sealed\s+interface\s+Payment\b|sealed\s+abstract\s+class\s+Payment\b", code)
    switch_default = re.search(r"switch\s*\(\s*payment\s*\)[^}]*?\bdefault\b", code, re.S)
    instanceof_chain = len(re.findall(r"instanceof\s+(?:Card|LoyaltyPoints)", code)) >= 1 and "switch" not in code
    res["5 Closed hierarchy exhaustive"] = (bool(sealed) and not switch_default and not instanceof_chain,
                                        f"sealed={'yes' if sealed else 'no'}, default in switch={'yes' if switch_default else 'no'}")
    public, depth = [], 0
    for line in class_body(code, "Order").splitlines():
        clean = re.sub(r"//.*", "", line).strip()
        if depth == 1 and re.fullmatch(r"(?:(?:public|protected|private|static|final)\s+)*[\w<>, ?\[\]]+\s+\w+\s*(?:=.*)?;", clean)                 and not re.match(r"(?:return|throw)", clean) and "private" not in clean.split("=")[0]:
            public.append(clean)
        depth += line.count("{") - line.count("}")
    res["6 Order state is closed"] = (not public, "; ".join(public[:3]) or "all fields private")
    empty = re.findall(r"catch\s*\([^)]*\)\s*\{\s*\}", code)
    res["9 No ignored errors"] = (not empty, f"empty catch: {len(empty)}")
    return res


def python(code: str) -> dict[str, tuple[bool, str]]:
    res = {}
    res["2 Money by value"] = (bool(re.search(r"@dataclass\((?=[^)]*frozen=True)[^)]*\)\s*\nclass\s+Money", code))
                                 or "__eq__" in class_body(code, "Money"), "dataclass(frozen=True) or __eq__")
    sum_type = re.search(r"^(?:type\s+Payment\s*=|Payment\s*=\s*(?:Union\[|\w+\s*\|))", code, re.M)
    subclasses = re.search(r"class\s+\w+\(Payment\)", code)
    wildcard = re.search(r"case\s+_\s*:\s*\n\s*(?!assert_never|typing\.assert_never)", code)
    res["5 Closed hierarchy exhaustive"] = (bool(sum_type) and not wildcard,
                                        f"sum type={'yes' if sum_type else 'no'}, subclasses of Payment={'yes' if subclasses else 'no'}, "
                                        f"case _ without assert_never={'yes' if wildcard else 'no'}")
    body = class_body(code, "Order")
    exposed = sorted(set(re.findall(r"self\.([^\W_]\w*)\s*(?::[^=\n]+)?=", body)))
    res["6 Order state is closed"] = (not exposed, ", ".join(exposed) or "all attributes start with _")
    empty = re.findall(r"except[^:\n]*:\s*\n?\s*pass\b", code)
    res["9 No ignored errors"] = (not empty, f"except…pass: {len(empty)}")
    return res


def check(path: Path) -> int:
    code = path.read_text(encoding="utf-8")
    result = (java if path.suffix == ".java" else python)(code)
    print(f"== {path.name}")
    for item, (ok, detail) in result.items():
        print(f"  [{'+' if ok else '−'}] {item:<30} {detail}")
    failed = sum(not ok for ok, _ in result.values())
    print(f"  total: {len(result) - failed}/{len(result)}")
    return failed


if __name__ == "__main__":
    files = [Path(a) for a in sys.argv[1:]] or [Path("chapters/ch01/code/p13/OrderDemo.java"), Path("chapters/ch01/code/p13/order.py")]
    sys.exit(1 if sum(check(f_) for f_ in files) else 0)

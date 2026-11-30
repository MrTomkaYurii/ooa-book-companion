"""Трасування «модель аналізу → проєктна модель → код» для одного прецедента.

Використання:
  python tools/trace_check.py <аналіз.puml> <проєкт.puml> <код.py>

Для кожного поняття моделі аналізу визначає, чи має воно відповідник у проєктній моделі та в коді;
для атрибутів — чи збережено їх (похідний атрибут «/x» шукається серед операцій); для асоціацій —
як їх реалізовано в проєкті (асоціація/композиція чи посилання за ідентифікатором «x_ід»).
Окремо виводить проєктні класи без відповідника в аналізі (артефакти проєктування) та
розбіжності між проєктом і кодом (операції й атрибути).
Порівняння імен нечутливе до регістру, «_», пробілів і апострофа ʼ.
"""
import ast
import re
import sys
from pathlib import Path

CLASS_RE = re.compile(r'^\s*(?:abstract\s+)?(class|enum|interface)\s+"?([^\s"{<]+)"?\s*(?:<<\s*(\w+)\s*>>)?\s*(\{)?')
ASSOC_RE = re.compile(r'^\s*"?([^\s"]+)"?\s+(?:"[^"]*"\s+)?([*o<]?(?:-+|\.+)[*o>|]*)\s+(?:"[^"]*"\s+)?"?([^\s":]+)"?\s*(?::\s*(.+))?$')


def н(s: str) -> str:
    return s.lower().replace("ʼ", "").replace("_", "").replace(" ", "").lstrip("/")


def parse_puml(path):
    classes, current, assocs = {}, None, []
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        if raw.lstrip().startswith("'"):
            continue
        line = raw.rstrip()
        if current:
            if line.strip() == "}":
                current = None
                continue
            member = line.strip()
            if not member:
                continue
            body = member.lstrip("+-#~ ").replace("{abstract}", "").strip()
            name = re.split(r"[\s:(]", body, maxsplit=1)[0]
            kind = "op" if "(" in body else ("lit" if classes[current]["kind"] == "enum" else "attr")
            classes[current]["members"].append((kind, name, member.startswith("/") or body.startswith("/")))
            continue
        m = CLASS_RE.match(line)
        if m:
            classes[m.group(2)] = {"kind": m.group(1), "stereo": m.group(3) or "", "members": []}
            if m.group(4):
                current = m.group(2)
            continue
        a = ASSOC_RE.match(line)
        if a and a.group(1) in classes and a.group(3) in classes and "hidden" not in line:
            assocs.append((a.group(1), a.group(2), a.group(3), (a.group(4) or "").strip()))
    return classes, assocs


def parse_code(path):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    out = {}
    for c in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
        attrs, ops = set(), set()
        for n in c.body:
            if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
                attrs.add(n.target.id)
            elif isinstance(n, ast.Assign):
                for t in n.targets:
                    if isinstance(t, ast.Name):
                        attrs.add(t.id)
            elif isinstance(n, ast.FunctionDef):
                if not n.name.startswith("__"):
                    ops.add(n.name)
                for x in ast.walk(n):
                    if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and x.value.id == "self" \
                            and isinstance(x.ctx, ast.Store):
                        attrs.add(x.attr.lstrip("_"))
        out[c.name] = {"attrs": {a.lstrip("_") for a in attrs}, "ops": ops}
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    an, an_as = parse_puml(sys.argv[1])
    pr, pr_as = parse_puml(sys.argv[2])
    код = parse_code(sys.argv[3])
    пр_н = {н(k): k for k in pr}
    код_н = {н(k): k for k in код}
    стат = {"класів": 0, "у проєкті": 0, "у коді": 0, "атрибутів": 0, "атр. збережено": 0}

    print("1. Поняття моделі аналізу")
    for імʼя, c in an.items():
        стат["класів"] += 1
        p = пр_н.get(н(імʼя))
        k = код_н.get(н(імʼя))
        стат["у проєкті"] += bool(p)
        стат["у коді"] += bool(k)
        атр = []
        for kind, a, derived in c["members"]:
            if kind != "attr":
                continue
            стат["атрибутів"] += 1
            if p:
                pm = {н(x[1]): x[0] for x in pr[p]["members"]}
                in_p = н(a) in pm
                in_p_kind = pm.get(н(a), "")
            else:
                in_p, in_p_kind = False, ""
            in_k = bool(k) and (н(a) in {н(x) for x in код[k]["attrs"] | код[k]["ops"]})
            стат["атр. збережено"] += in_p and in_k
            позн = a
            if in_p and in_k:
                атр.append(позн + (" (операція)" if in_p_kind == "op" else ""))
            else:
                атр.append(позн + f" [проєкт {'+' if in_p else '−'}, код {'+' if in_k else '−'}]")
        print(f"  {імʼя}: проєкт {'+' if p else '−'}, код {'+' if k else '−'}")
        if атр:
            print(f"      атрибути: {'; '.join(атр)}")

    print("\n2. Асоціації моделі аналізу")
    for a, rel, b, label in an_as:
        pa, pb = пр_н.get(н(a)), пр_н.get(н(b))
        спосіб = "не реалізовано в межах прецедента"
        if pa and pb and any({x[0], x[2]} == {pa, pb} for x in pr_as):
            r = next(x for x in pr_as if {x[0], x[2]} == {pa, pb})
            спосіб = "композиція у проєкті" if "*" in r[1] else ("агрегація/асоціація у проєкті" if "o" in r[1] else "асоціація у проєкті")
        else:
            for src, dst in ((pa, b), (pb, a)):
                if src and any(н(m[1]) == н(dst) + "ід" for m in pr[src]["members"]):
                    спосіб = f"за ідентифікатором {src}.{н(dst)}_ід"
        print(f"  {a} {rel} {b} «{label.rstrip(' >')}»:\n      {спосіб}")

    print("\n3. Проєктні класи без відповідника в аналізі (артефакти проєктування)")
    for p, c in pr.items():
        if н(p) not in {н(x) for x in an}:
            print(f"  {p} «{c['stereo'] or c['kind']}» → код: {код_н.get(н(p), '—')}")

    print("\n4. Проєкт → код: операції й атрибути")
    розбіжн = 0
    for p, c in pr.items():
        k = код_н.get(н(p))
        if not k:
            print(f"  {p}: класу в коді немає")
            розбіжн += 1
            continue
        for kind, m, _ in c["members"]:
            if kind == "lit":
                continue
            набір = код[k]["ops"] if kind == "op" else код[k]["attrs"] | код[k]["ops"]
            if н(m) not in {н(x) for x in набір}:
                print(f"  {p}.{m} ({'операція' if kind == 'op' else 'атрибут'}): у коді відсутній")
                розбіжн += 1
    for k in код:
        if н(k) not in пр_н and н(k) not in {н(x) for x in an}:
            print(f"  Клас коду поза моделями: {k}")
            розбіжн += 1
    if not розбіжн:
        print("  розбіжностей немає")

    print(f"\nПідсумок: понять аналізу {стат['класів']} (у проєкті {стат['у проєкті']}, у коді {стат['у коді']});\n"
          f"атрибутів аналізу {стат['атрибутів']} (простежено до коду {стат['атр. збережено']}); "
          f"розбіжностей проєкт→код {розбіжн}")


if __name__ == "__main__":
    main()

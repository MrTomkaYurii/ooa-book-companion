"""Прагматична перевірка моделі прецедентів (підрозділ 4.2).

  python tools/uc_check.py <requirements.json> <діаграма.puml>... [--summary <out.json>]

Валідатор метамоделі (UseCaseModel.java) перевіряє правильність моделі за UML 2.5.1; цей інструмент перевіряє
прагматику — чи модель корисна як модель вимог. Коди дефектів ДП1–ДП10 відповідають типології табл. 4.24:
 ДП1 назва прецедента не «дієслово + об'єкт»;      ДП2 CRUD-прецеденти або «Керувати …»;
 ДП3 крок інтерфейсу чи технічна дія як прецедент; ДП4 прецедент без актора, не включений і не розширювальний;
 ДП5 актор без прецедентів або пов'язаний з актором; ДП6 сама система як актор;
 ДП7 функціональна декомпозиція (ланцюжок include) або цикл include;
 ДП8 extend без умови або без точки розширення в базовому прецеденті;
 ДП9 прецедент без ідентифікатора чи без системних вимог; посилання вимог на відсутній прецедент;
 ДП10 актор не відповідає зацікавленій стороні чи зовнішній системі опису архітектури.
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ACTOR = re.compile(r'^\s*actor\s+"([^"]+)"\s+as\s+(\S+)')
UC = re.compile(r'^\s*usecase\s+"([^"]+)"\s+as\s+(\S+)')
SUBJ = re.compile(r'^\s*rectangle\s+"([^"]+)"\s*\{')
ASSOC = re.compile(r'^\s*(\S+)\s+--\s+(\S+)\s*$')
INCL = re.compile(r'^\s*(\S+)\s+\.\.>\s+(\S+)\s*:\s*<<include>>')
EXT = re.compile(r'^\s*(\S+)\s+\.\.>\s+(\S+)\s*:\s*<<extend>>(?:\\n\[(.+)\])?')
CRUD = {"створити", "додати", "редагувати", "змінити", "оновити", "видалити", "переглянути"}
UI = re.compile(r"\b(?:натиснути|ввести|кнопк\w*|екран\w*|форм[уаи]|увійти|вийти|авторизуватися|"
                r"зареєструватися|меню)\b|зберегти в|базі даних", re.I)
SYSTEM = re.compile(r"^(система|платформа|сервер|база даних)$", re.I)


def clean(s):
    return s.replace("\\n", " ").strip()


def parse(files):
    m = {"subject": None, "actors": {}, "cases": {}, "eps": defaultdict(list), "assoc": [], "incl": [], "ext": []}
    for f in files:
        for line in Path(f).read_text(encoding="utf-8").splitlines():
            if (g := SUBJ.match(line)) and not m["subject"]:
                m["subject"] = g.group(1)
            elif g := ACTOR.match(line):
                m["actors"][g.group(2)] = clean(g.group(1))
            elif g := UC.match(line):
                parts = g.group(1).split("\\n--\\n")
                m["cases"][g.group(2)] = clean(parts[0])
                if len(parts) > 1:
                    m["eps"][g.group(2)] += [e for e in parts[1].split("\\n") if e and not e.startswith("точки")]
            elif g := INCL.match(line):
                m["incl"].append((g.group(1), g.group(2)))
            elif g := EXT.match(line):
                m["ext"].append((g.group(1), g.group(2), g.group(3)))
            elif g := ASSOC.match(line):
                m["assoc"].append((g.group(1), g.group(2)))
    return m


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = [a for a in sys.argv[1:]]
    summary = None
    if "--summary" in args:
        i = args.index("--summary")
        summary = args[i + 1]
        del args[i:i + 2]
    spec = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    m = parse(args[1:])
    actors, cases = m["actors"], m["cases"]
    issues, stats = [], Counter()

    def bad(code, text):
        issues.append((code, text))
        stats[code] += 1

    print(f"Модель прецедентів: предмет «{m['subject']}»; акторів {len(actors)}, прецедентів {len(cases)}, "
          f"асоціацій {len(m['assoc'])}, include {len(m['incl'])}, extend {len(m['ext'])}")
    ucid = {a: (re.match(r"(UC\d+)\s+(.*)", n).groups() if re.match(r"UC\d+\s", n) else (None, n))
            for a, n in cases.items()}
    # ДП1, ДП3
    for a, (i, name) in ucid.items():
        words = name.split()
        if not re.search(r"(ти|тися|тись)$", words[0].lower()) or len(words) < 2:
            bad("ДП1", f"«{name}»: назва не має форми «дієслово + об'єкт»")
        if UI.search(name):
            bad("ДП3", f"«{name}»: крок інтерфейсу або технічна дія, а не мета актора")
    # ДП2
    by_obj = defaultdict(list)
    for a, (i, name) in ucid.items():
        w = name.split()
        if w[0].lower() in CRUD:
            by_obj[w[-1].lower()].append(name)
        if w[0].lower() == "керувати":
            bad("ДП2", f"«{name}»: узагальнена назва «Керувати …» приховує окремі цілі")
    for obj, names in by_obj.items():
        if len(names) >= 2:
            bad("ДП2", "CRUD-прецеденти над одним об'єктом: " + ", ".join(f"«{n}»" for n in names))
    # асоціації
    linked_uc = {x for p in m["assoc"] for x in p if x in cases}
    actor_uc = defaultdict(set)
    for x, y in m["assoc"]:
        if x in actors and y in actors:
            bad("ДП5", f"асоціація між акторами «{actors[x]}» і «{actors[y]}»")
        for p, q in ((x, y), (y, x)):
            if p in actors and q in cases:
                actor_uc[p].add(q)
    for a, n in actors.items():
        if not actor_uc[a]:
            bad("ДП5", f"актор «{n}» не пов'язаний з жодним прецедентом")
        if SYSTEM.match(n) or n == m["subject"]:
            bad("ДП6", f"актор «{n}» — це сама система (предмет), а не зовнішня роль")
    targets = {b for _, b in m["incl"]} | {a for a, _, _ in m["ext"]}
    for a, n in cases.items():
        if a not in linked_uc and a not in targets:
            bad("ДП4", f"«{n}»: прецедент без актора, не включений і не розширювальний")
    # ДП7
    inc = defaultdict(set)
    for a, b in m["incl"]:
        inc[a].add(b)
    for a in list(inc):
        for b in inc[a]:
            if inc.get(b):
                for c in inc[b]:
                    bad("ДП7", f"ланцюжок include «{cases[a]}» → «{cases[b]}» → «{cases[c]}»: функціональна декомпозиція")
    seen = set()

    def reach(s, path):
        for t in inc.get(s, ()):
            if t in path:
                key = frozenset(path)
                if key not in seen:
                    seen.add(key)
                    bad("ДП7", "цикл include: " + " → ".join(cases[p] for p in path + [t]))
            else:
                reach(t, path + [t])
    for s in list(inc):
        reach(s, [s])
    # ДП8
    for a, b, cond in m["ext"]:
        if not cond:
            bad("ДП8", f"extend «{cases[a]}» → «{cases[b]}» без умови")
        if not m["eps"].get(b):
            bad("ДП8", f"базовий прецедент «{cases[b]}» не має точок розширення")
    # ДП9
    refs = defaultdict(set)
    for r in spec["системні_вимоги"]:
        for t in r.get("трасування", []):
            if t.startswith("uc:"):
                refs[t[3:]].add(r["id"])
    ids = {i for i, _ in ucid.values() if i}
    for a, (i, name) in ucid.items():
        if not i:
            bad("ДП9", f"«{name}»: прецедент без ідентифікатора, на нього не можуть посилатися вимоги")
        elif not refs.get(i):
            bad("ДП9", f"{i} «{name}»: жодна системна вимога не посилається на прецедент")
    for i in sorted(set(refs) - ids, key=lambda s: int(s[2:])):
        bad("ДП9", f"вимоги {', '.join(sorted(refs[i]))} посилаються на {i}, якого немає в моделі")
    # ДП10
    allowed = {v.split(" (")[0] for v in spec["зацікавлені_сторони"].values()}
    ext_sys = set()
    for p in spec["моделі"]["c4"]:
        txt = (Path(args[0]).parent / p).read_text(encoding="utf-8")
        ext_sys |= set(re.findall(r'System_Ext\(\s*\w+\s*,\s*"([^"]+)"', txt))
    for a, n in actors.items():
        if n not in allowed and n not in ext_sys and not SYSTEM.match(n):
            bad("ДП10", f"актор «{n}» не є ні зацікавленою стороною, ні зовнішньою системою опису архітектури")

    for code in [f"ДП{k}" for k in range(1, 11)]:
        rows = [t for c, t in issues if c == code]
        print(f"[{'так' if not rows else 'НІ '}] {code}: зауважень {len(rows)}")
        for t in rows:
            print(f"      {t}")
    print(f"Підсумок: зауважень {sum(stats.values())}; прецедентів з вимогами "
          f"{sum(1 for i, _ in ucid.values() if i and refs.get(i))} з {len(cases)}")
    if summary:
        Path(summary).write_text(json.dumps({"прецедентів": len(cases), "дефекти": dict(stats)}, ensure_ascii=False),
                                 encoding="utf-8")


if __name__ == "__main__":
    main()

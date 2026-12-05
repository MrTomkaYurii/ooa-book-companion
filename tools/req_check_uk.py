"""Перевірка специфікації вимог за критеріями ISO/IEC/IEEE 29148:2018 і зв'язку з моделями ООА (підрозділ 4.1).

  python tools/req_check.py <requirements.json> [--summary <out.json>]

Перевіряє системні вимоги:
 (1) атрибути (тип, батьківська вимога, пріоритет, обґрунтування, метод верифікації);
 (2) мовні критерії — нечіткі терміни за категоріями 29148 (українські відповідники);
 (3) формулювання: суб'єкт «система», модальність «повинна», заперечення, шаблон EARS;
 (4) одиничність — одна вимога виражає одну здатність;
 (5) вимірюваність вимог якості;
 (6) трасування до моделей ООА: прецеденти, класи, атрибути, стани, переходи, події, OCL, C4, ADR;
 (7) узгодженість з автоматом станів (назви станів у тексті, часові події after(...));
 (8) набір вимог: унікальність, батьківські вимоги, покриття зацікавлених сторін і прецедентів.
Коди дефектів ДВ1–ДВ10 відповідають типології табл. 4.13.
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

W = r"[\wʼ']"
VAGUE = {
    "найвищий ступінь": r"найкращ\w*|найшвидш\w*|максимальн\w*|оптимальн\w*",
    "суб'єктивна оцінка": r"зручн\w*|інтуїтивн\w*|дружн\w*|ефективн\w*|гнучк\w*|сучасн\w*|висок\w*",
    "нечіткі прислівники й прикметники": r"швидк\w*|своєчасн\w*|достатн\w*|значн\w*|суттєв\w*|належн\w*|"
                                        r"відповідн\w*|зазвичай|як правило|майже завжди|деяк\w*",
    "відкритий перелік": r"тощо|і т\. ?д\.|і т\. ?п\.|та інше|але не обмежуючись",
    "лазівка": r"якщо можливо|за можливості|по можливості|за потреби|у разі потреби|де доцільно|за необхідності",
    "порівняння без еталона": r"краще|швидше|більш \w+",
    "займенник без антецедента": r"^(?:він|вона|воно|вони|це|цей|ця|ці)\b",
}
SUBJ = r"(?:система|платформа|сервіс «[^»]+»)"
MODAL = r"(?:повинна|повинен|повинно)"
EARS = [("подієва (Коли…)", r"^коли .+?, (?=" + SUBJ + ")"), ("станова (Поки…)", r"^поки .+?, (?=" + SUBJ + ")"),
        ("небажана поведінка (Якщо…, то…)", r"^якщо .+?, то (?=" + SUBJ + ")"),
        ("необов'язкова (За наявності…)", r"^за наявності .+?, (?=" + SUBJ + ")")]
INF = r"\w+(?:ти|тися|тись)\b"
NONSINGULAR = re.compile(INF + r"(?:\s+[\w«»ʼ']+){0,4}?\s+(?:і|й|та|або)\s+(?:[\w«»ʼ']+\s+){0,2}?" + INF)
TYPES = {"функціональна", "якість", "обмеження", "інтерфейс"}
PRIOR = {"must", "should", "could", "won't"}
VERIF = {"тест", "аналіз", "інспекція", "демонстрація"}
NEED = ["тип", "батьківська", "пріоритет", "обґрунтування", "верифікація"]


def load_models(spec, base):
    m = spec["моделі"]
    dom = (base / m["предметна_область"]).read_text(encoding="utf-8")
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
    sm = (base / m["автомат"]).read_text(encoding="utf-8")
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
    return {"uc": set(m["прецеденти"]), "клас": classes, "атрибут": attrs, "стан": states,
            "перехід": set(trans), "подія": events, "ocl": ocl, "c4": c4, "adr": adr}, trans


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    path = Path(sys.argv[1])
    summary = sys.argv[sys.argv.index("--summary") + 1] if "--summary" in sys.argv else None
    spec = json.loads(path.read_text(encoding="utf-8"))
    models, trans = load_models(spec, path.parent)
    reqs = spec["системні_вимоги"]
    szs = {r["id"]: r for r in spec["вимоги_зацікавлених_сторін"]}
    issues = defaultdict(list)          # id -> [(код, текст)]
    stats = Counter()

    def bad(rid, code, text):
        issues[rid].append((code, text))
        stats[code] += 1

    print(f"Специфікація: {spec['специфікація']}, версія {spec['версія']}")
    print(f"Системних вимог {len(reqs)}, вимог зацікавлених сторін {len(szs)}; "
          f"елементів моделей: класифікаторів {len(models['клас'])}, атрибутів {len(models['атрибут'])}, "
          f"станів {len(models['стан'])}, переходів {len(models['перехід'])}, подій {len(models['подія'])}, "
          f"обмежень OCL {len(models['ocl'])}")
    sections = [("1. Атрибути вимог", []), ("2. Мовні критерії (нечіткі терміни)", []),
                ("3. Формулювання і шаблон", []), ("4. Одиничність", []), ("5. Вимірюваність вимог якості", []),
                ("6. Трасування до моделей ООА", []), ("7. Узгодженість з автоматом станів", [])]
    patterns = Counter()
    for r in reqs:
        rid, t = r["id"], r["текст"]
        low = t.lower()
        # 1. Атрибути
        miss = [k for k in NEED if not str(r.get(k, "")).strip()]
        wrong = [k for k, ok in (("тип", r.get("тип") in TYPES), ("пріоритет", r.get("пріоритет") in PRIOR),
                                 ("верифікація", r.get("верифікація") in VERIF)) if r.get(k) and not ok]
        if miss or wrong:
            bad(rid, "ДВ7", "немає атрибутів: " + ", ".join(miss + [w + " (недопустиме значення)" for w in wrong]))
            sections[0][1].append(rid)
        # 2. Мова
        for cat, rx in VAGUE.items():
            found = re.findall(r"(?<![\w])(?:" + rx + r")", low)
            if found:
                bad(rid, "ДВ1", f"{cat}: «{', '.join(dict.fromkeys(found))}»")
                sections[1][1].append(rid)
        # 3. Формулювання
        lead = next((n for n, rx in EARS if re.match(rx, low)), "повсюдна")
        core = low
        for _, rx in EARS:
            core = re.sub(rx, "", core, count=1)
        if re.search(r"\bне\s+повин", low):
            bad(rid, "ДВ4", "заперечення: вимога каже, чого не робити")
            sections[2][1].append(rid)
        elif re.match(SUBJ + r"\s+" + MODAL + r"\b", core):
            patterns[lead] += 1
        elif re.search(r"\b(?:може|можуть|бажано|буде|будуть)\b", low):
            bad(rid, "ДВ2", "слабка модальність або суб'єкт не «система»: «" + " ".join(t.split()[:3]) + "…»")
            sections[2][1].append(rid)
        else:
            bad(rid, "ДВ5", "прихований суб'єкт (пасив) — шаблон не розпізнано")
            sections[2][1].append(rid)
        # 4. Одиничність
        m = NONSINGULAR.search(low)
        if m or len(re.findall(r"повин", low)) > 1:
            bad(rid, "ДВ3", f"кілька дій в одній вимозі: «{m.group(0) if m else 'повинна … повинна'}»")
            sections[3][1].append(rid)
        # 5. Вимірюваність
        if r.get("тип") == "якість" and not re.search(r"\d", t):
            bad(rid, "ДВ6", "вимога якості без числового критерію")
            sections[4][1].append(rid)
        # 6. Трасування
        tr = r.get("трасування", [])
        if not tr:
            bad(rid, "ДВ8", "немає трасування до моделей")
            sections[5][1].append(rid)
        for ref in tr:
            kind, _, name = ref.partition(":")
            if name not in models.get(kind, set()):
                bad(rid, "ДВ8", f"посилання на неіснуючий елемент «{ref}»")
                sections[5][1].append(rid)
        # 7. Узгодженість з автоматом
        uses_sm = any(x.split(":")[0] in ("стан", "перехід", "подія") for x in tr)
        if uses_sm:
            for q in re.findall(r"«([^»]+)»", t):
                if q not in models["стан"]:
                    bad(rid, "ДВ9", f"стан «{q}» відсутній в автоматі")
                    sections[6][1].append(rid)
            for ref in tr:
                if ref.startswith("перехід:"):
                    for lab in trans.get(ref[8:], []):
                        a = re.match(r"after\((.+?)\)", lab)
                        if a and re.search(r"\d+\s*(?:хв|с|год)\b", t) and a.group(1) not in t:
                            bad(rid, "ДВ9", f"у тексті інший час, ніж в автоматі: after({a.group(1)})")
                            sections[6][1].append(rid)
    for title, ids in sections:
        print(title)
        ids = list(dict.fromkeys(ids))
        print(f"   [{'так' if not ids else 'НІ '}] без зауважень {len(reqs) - len(ids)} з {len(reqs)}")
        for rid in ids:
            for code, text in issues[rid]:
                if (title[0] == "1" and code == "ДВ7") or (title[0] == "2" and code == "ДВ1") or \
                   (title[0] == "3" and code in ("ДВ2", "ДВ4", "ДВ5")) or (title[0] == "4" and code == "ДВ3") or \
                   (title[0] == "5" and code == "ДВ6") or (title[0] == "6" and code == "ДВ8") or \
                   (title[0] == "7" and code == "ДВ9"):
                    print(f"         {rid} {code}: {text}")
        if title[0] == "3":
            print("   розпізнані шаблони EARS: " + "; ".join(f"{k} — {v}" for k, v in patterns.most_common()))

    print("8. Набір вимог")
    ids = [r["id"] for r in reqs]
    set_issues = []
    dup = [i for i, c in Counter(ids).items() if c > 1]
    if dup:
        set_issues.append(f"повторені ідентифікатори: {', '.join(dup)}")
    for r in reqs:
        p = r.get("батьківська")
        if p and p not in szs:
            set_issues.append(f"{r['id']}: батьківська вимога {p} не існує")
    children = Counter(r.get("батьківська") for r in reqs)
    orphan = [s for s in szs if children[s] == 0]
    if orphan:
        set_issues.append(f"вимоги зацікавлених сторін без системних вимог: {', '.join(orphan)}")
    covered_st = {s["джерело"] for s in szs.values()} |         {g["власник"] for g in spec["бізнес_цілі"].values() if isinstance(g, dict) and g.get("власник")}
    silent = [f"{k} {v}" for k, v in spec["зацікавлені_сторони"].items() if k not in covered_st]
    if silent:
        set_issues.append(f"зацікавлені сторони без вимог: {', '.join(silent)}")
    ucs = {x[3:] for r in reqs for x in r.get("трасування", []) if x.startswith("uc:")}
    unc = sorted(models["uc"] - ucs)
    if unc:
        set_issues.append(f"прецеденти без системних вимог: {', '.join(unc)}")
    texts = Counter(r["текст"].strip().lower() for r in reqs)
    if any(c > 1 for c in texts.values()):
        set_issues.append("повторені тексти вимог")
    for s in set_issues:
        stats["ДВ10"] += 1
    print(f"   [{'так' if not set_issues else 'НІ '}] прогалин і порушень набору: {len(set_issues)}")
    for s in set_issues:
        print(f"         ДВ10: {s}")

    print("9. Зворотне трасування автомата станів (інформативно)")
    refs = {x for r in reqs for x in r.get("трасування", [])}
    free = sorted(t for t in models["перехід"] if "[*]" not in t and f"перехід:{t}" not in refs)
    print(f"   [інфо] переходів без жодної вимоги: {len(free)} з "
          f"{sum(1 for t in models['перехід'] if '[*]' not in t)}" + (f" ({', '.join(free)})" if free else ""))

    clean = [r["id"] for r in reqs if not issues[r["id"]]]
    print(f"Підсумок: вимог без зауважень {len(clean)} з {len(reqs)}; зауважень {sum(stats.values())}; "
          + ", ".join(f"{k} — {v}" for k, v in sorted(stats.items(), key=lambda x: int(x[0][2:]))))
    if summary:
        Path(summary).write_text(json.dumps({"версія": spec["версія"], "вимог": len(reqs), "без_зауважень": len(clean),
                                             "дефекти": dict(stats)}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

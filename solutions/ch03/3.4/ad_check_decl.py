"""Завдання 3.4-4. Декларативні правила відповідностей між видами замість закодованих В1–В3.

  python solutions/ch03/3.4/ad_check_decl.py <ad.json>

Розділи 1–3 і 5 виконує tools/ad_check.py; розділ 4 — правила з ad.json двох видів:
  «елементи»     — кожен елемент джерела (відбір регулярним виразом або видами C4) після перетворення назви
                   (шаблон, заміни) є серед елементів цілі; виняток дозволено лише з посиланням на ADR,
                   який існує, має статус «прийнято» і називає цей елемент;
  «потік подій»  — кожна подія мапи контекстів має на діаграмі контейнерів шлях видавець → брокер → підписник
                   з назвою події на обох звʼязках.
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

КОРІНЬ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(КОРІНЬ / "tools"))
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
        return bool(re.search(r"^Статус:\s*прийнято", t, re.M)) and element in t
    return False


def rule_elements(base, ad, r):
    source = select(base / r["джерело"], r["відбір"])
    target = set(select(base / r["ціль"], r["відбір_цілі"]))
    missing, excused, bad_excuse = [], [], []
    for name in source:
        wanted = r.get("шаблон", "{}").format(r.get("заміни", {}).get(name, name))
        if wanted in target:
            continue
        adr = r.get("винятки", {}).get(name)
        if adr and adr_justifies(base / ad["рішення"], adr, name):
            excused.append(f"{name} (ADR-{adr})")
        elif adr:
            bad_excuse.append(f"{name}: ADR-{adr} не існує, не прийнятий або не називає елемент")
        else:
            missing.append(name)
    details = f"елементів джерела {len(source)}, без відповідника: {', '.join(missing) or 'немає'}"
    if excused:
        details += f"; винятки за рішеннями: {', '.join(excused)}"
    if bad_excuse:
        details += f"; НЕЧИННІ винятки: {'; '.join(bad_excuse)}"
    ok = bool(source) and not missing and not bad_excuse
    return ok, details, []


def rule_events(base, ad, r):
    text = (base / r["джерело"]).read_text(encoding="utf-8")
    alias = {m.group(2): m.group(1) for m in re.finditer(r'^component\s+"([^"\\]+)[^"]*"\s+as\s+(\w+)', text, re.M)}
    # у мапі контекстів D ..> U : «подія X» — верховий контекст U публікує, низовий D підписаний
    events = [(m.group(3), alias[m.group(2)], alias[m.group(1)])
              for m in re.finditer(r'^(\w+)\s+\.\.>\s+(\w+)\s*:.*?подія\s+(\w+)', text, re.M)]
    els, _ = c4_elements(base / r["ціль"])
    ids = {e["name"]: k for k, e in els.items()}
    rels = [m.groups() for m in map(REL_LABEL.match, (base / r["ціль"]).read_text(encoding="utf-8").splitlines()) if m]
    broker = ids[r["брокер"]]
    lines = []
    for event, publisher, subscriber in events:
        pub, sub = (ids.get(r["шаблон"].format(x)) for x in (publisher, subscriber))
        publishers = [els[a]["name"] for a, b, lab in rels if b == broker and event in lab]
        to_sub = [lab for a, b, lab in rels if a == broker and b == sub]
        faults = []
        if not any(a == pub and b == broker and event in lab for a, b, lab in rels):
            faults.append(f"немає «{publisher} → брокер» з назвою події"
                          + (f" (натомість її публікує {', '.join(publishers)})" if publishers else ""))
        if not to_sub:
            faults.append(f"немає звʼязку «брокер → {subscriber}»")
        elif not any(event in lab for lab in to_sub):
            faults.append(f"звʼязок «брокер → {subscriber}» не називає подію («{to_sub[0]}»)")
        lines.append((event, publisher, subscriber, faults))
    ok = bool(lines) and not any(f for *_x, f in lines)
    detail = [f"{e}: {p} → {s}: " + ("; ".join(f) if f else "шлях є") for e, p, s, f in lines]
    return ok, f"подій у мапі контекстів {len(lines)}, з невідповідностями {sum(bool(x[3]) for x in lines)}", detail


def main(path):
    base = path.parent
    ad = json.loads(path.read_text(encoding="utf-8"))
    # розділи 1–3 і 5 — засобом книги з порожнім переліком відповідностей
    stripped = base / "_no_rules.json"
    stripped.write_text(json.dumps(dict(ad, відповідності=[]), ensure_ascii=False), encoding="utf-8")
    try:
        out = subprocess.run([sys.executable, str(КОРІНЬ / "tools/frozen-uk/ad_check.py"), str(stripped)],
                             capture_output=True, encoding="utf-8").stdout.rstrip().splitlines()
    finally:
        stripped.unlink()
    print("\n".join(out[:-1]))
    base_problems = int(out[-1].split()[-1])
    print("4д. Декларативні відповідності")
    failed = 0
    for r in ad["відповідності"]:
        ok, text, detail = {"елементи": rule_elements, "потік подій": rule_events}[r["вид"]](base, ad, r)
        failed += not ok
        print(f"   [{'так' if ok else 'НІ '}] {r['назва']}: {text}")
        for d in detail:
            print(f"         {d}")
    print(f"Підсумок: перевірок з невідповідностями {base_problems + failed}")
    return base_problems + failed


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(1 if main(Path(sys.argv[1])) else 0)

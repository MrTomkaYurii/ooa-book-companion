"""Завдання 7.2-4 (матриця з урахуванням асоціацій) і 7.2-5 (операція змінитиАдресуДоставки).

  python solutions/ch07/7.2/task4_5.py   (після task2_3.py)

Матриця: reads() беруться з chapters/ch07/code/p72-uk/inv_matrix.py без змін.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ssd_ext  # noqa: E402,F401  — до імпорту inv_matrix, щоб load_ocl читав і операції-запити
from kit import HERE, P72, analyse, cs, run, summary  # noqa: E402
import inv_matrix  # noqa: E402
from ssd_check_uk import Model, load_ocl, parse_contracts, parse_domain  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
CT, OCL = P72 / "contracts_v5.ct", P72 / "delivery_v6.ocl"


def matrix(ct, ocl, both_ends):
    """Те саме правило, що в inv_matrix.main(); з both_ends обидва кінці асоціації — одна властивість."""
    domain = parse_domain(cs.MODEL)
    roles, contracts, _ = parse_contracts(ct)
    model = Model(domain, roles)
    load_ocl(ocl, model)

    def canon(name):
        key = tuple(name.split(".", 1))
        return f"асоціація{model.roles[key][0]}" if both_ends and key in model.roles else name

    invs = [(c, n, inv_matrix.reads(model, c, ast)) for c, n, ast, _ in model.invs if c not in domain["datatypes"]]
    target = {f"{c}.{r}": t for (c, r), (_, _, _, t) in model.roles.items()}
    cells = {}
    for op in (c for c in contracts if c.changes and c.changes != "немає"):
        frame = {s.strip() for s in op.changes.split(",")}
        framed = {canon(f): f for f in frame if "." in f}
        for cls, name, reads in invs:
            hit = sorted(f"{framed[canon(r)]} → читає {r}" for r in reads if canon(r) in framed)
            hit += [f"+{x}" for x in frame if "." not in x and (
                cls == x or any(f.startswith(x + ".") for f in reads) or any(target.get(f) == x for f in reads))]
            if hit:
                cells[(op.name, name)] = hit
    operations = [c.name for c in contracts if c.changes and c.changes != "немає"]
    return cells, operations, len(invs)


print("===== Завдання 4")
old, operations, count = matrix(CT, OCL, False)
new, _, _ = matrix(CT, OCL, True)
print(f"пар «операція × інваріант»: {len(operations) * count}; за іменами ролей: {len(old)}; "
      f"з обома кінцями асоціацій: {len(new)}; нових зобовʼязань: {len(set(new) - set(old))}; "
      f"зниклих: {len(set(old) - set(new))}")
for key in sorted(set(new) - set(old)):
    print(f"   {key[0]} × {key[1]}: {'; '.join(new[key])}")
queried, _, _ = matrix(CT, HERE / "delivery_v6_query.ocl", True)
print(f"той самий скрипт на обмеженнях із сплачено() (завдання 3): {len(queried)} зобовʼязань; "
      f"загублено порівняно з прямим записом: {len(set(new) - set(queried))}")
for key in sorted(set(new) - set(queried)):
    print(f"   {key[0]} × {key[1]}")

# ---------------- завдання 5
print("===== Завдання 5")
folder = HERE / "address"
folder.mkdir(exist_ok=True)
CONTRACT = """
операція змінитиАдресуДоставки(замовлення : Замовлення, адреса : Адреса)
  прецедент: UC14
  актор: Клієнт
  зміни: Доставка.адреса
  pre П1_доПередачі: замовлення.статус = СтатусЗамовлення::створено or замовлення.статус = СтатусЗамовлення::оплачено or замовлення.статус = СтатусЗамовлення::готується or замовлення.статус = СтатусЗамовлення::готово
  pre П2_адресаПовна: адреса.місто.size() > 0 and адреса.вулиця.size() > 0 and адреса.будинок.size() > 0
  ефект:
    нехай д := замовлення.доставка
    встановити д.адреса := адреса
  post Q1_новаАдреса: замовлення.доставка.адреса.місто = адреса.місто and замовлення.доставка.адреса.вулиця = адреса.вулиця and замовлення.доставка.адреса.будинок = адреса.будинок
кінець
"""
ct = folder / "contracts_address.ct"
ct.write_text(CT.read_text(encoding="utf-8").rstrip("\n") + "\n" + CONTRACT, encoding="utf-8", newline="\n")
ssd = folder / "ssd_uc14.puml"
ssd.write_text("""@startuml ssd_uc14
' прецедент: UC14
skinparam monochrome true
hide footbox
actor "Клієнт" as К
participant ":Платформа доставки" as С <<система>>
К -> С : змінитиАдресуДоставки(замовлення, адреса)
С --> К : підтвердження або відмова
@enduml
""", encoding="utf-8", newline="\n")
(folder / "snapshot_typed.json").write_bytes((P72 / "snapshot_typed.json").read_bytes())

NEW_ADDRESS = {"місто": "Київ", "вулиця": "Антоновича", "будинок": "7"}


def step(address, expect):
    return {"ssd": "ssd_uc14.puml", "кроки": [{"оп": "змінитиАдресуДоставки",
            "арг": {"замовлення": "@з1", "адреса": address}, "очікування": expect}]}


source = json.loads((P72 / "с1_картка.json").read_text(encoding="utf-8"))
segments = source["сегменти"]
after_accept = next(i for i, s in enumerate(segments) if "прийнятиЗамовлення" in [k["оп"] for k in s["кроки"]]) + 1
data = json.loads(json.dumps(source))
data["назва"] = "основний потік зі зміною адреси під час приготування; після передачі — відмова"
data["сегменти"] = (segments[:after_accept] + [step(NEW_ADDRESS, "успіх")] + segments[after_accept:-1]
                    + [step(NEW_ADDRESS, "відмова: П1_доПередачі")] + segments[-1:])
positive = folder / "с8_зміна_адреси.json"
positive.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
data = json.loads(json.dumps(source))
data["назва"] = "порожня вулиця — відмова"
data["сегменти"] = segments[:1] + [step({"місто": "Київ", "вулиця": "", "будинок": "7"}, "відмова: П2_адресаПовна")]
negative = folder / "с9_неповна_адреса.json"
negative.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
scenarios = []
for path in cs.SCEN:
    (folder / path.name).write_bytes(path.read_bytes())
    scenarios.append(folder / path.name)
scenarios += [positive, negative]
ssds = [*cs.SSD, ssd]

lines = ct.read_text(encoding="utf-8").split("\n")
mutants = [m for m in cs.mutants(lines) if m[1] == "змінитиАдресуДоставки"]
base, rows = analyse(ct, OCL, mutants=mutants, scenarios=scenarios, ssds=ssds)
print(f"зауважень у вихідній версії: {len(base)}")
for item in sorted(base):
    print("  ", item[0], item[1], item[2], item[3][:200])
print("мутанти нової операції:", summary(rows)[0])
for kind, _, _, text, rules in rows:
    print(f"   {kind} {text[:70]:70} → {', '.join(sorted(rules)) or 'ВИЖИВ'}")
base, rows = analyse(ct, OCL, scenarios=scenarios, ssds=ssds)
line, alive = summary(rows)
print("усі операції:", line)
for kind, op, _, text, _ in alive:
    print(f"   вижив: {kind} {op}: {text}")
cells, operations, count = matrix(ct, OCL, True)
mine = sorted(n for o, n in cells if o == "змінитиАдресуДоставки")
print(f"зобовʼязань нової операції: {len(mine)} {mine}")
domain = parse_domain(cs.MODEL)
roles, _, _ = parse_contracts(ct)
model = Model(domain, roles)
load_ocl(OCL, model)
readers = [n for c, n, ast, _ in model.invs if c not in domain["datatypes"]
           and "Доставка.адреса" in inv_matrix.reads(model, c, ast)]
print(f"інваріантів, що читають Доставка.адреса: {len(readers)}")

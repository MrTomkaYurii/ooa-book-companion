"""Завдання 2.1-5 (автоматизована частина). Що містить platform.uml (модель для Papyrus) порівняно з рис. 5.7.

  python solutions/ch02/2.1/compare_papyrus.py [шлях_до_рис_5_7.puml]

1) Класифікатори, атрибути й асоціації: platform.uml (XMI, Eclipse UML2) ↔ PlantUML-специфікація рис. 5.7.
2) Властивості елементів, які є в XMI як окремі поля моделі, а в PlantUML — лише текст або відсутні
   (саме їх Papyrus дозволяє редагувати як модель).
Без аргументу шукає специфікацію рис. 5.7 у ../figures/specs_puml/ch05/fig5_1_domain_model.puml (проєкт книги).
"""
import collections
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ТУТ = Path(__file__).resolve().parent
КОРІНЬ = ТУТ.parents[2]
sys.path.insert(0, str(КОРІНЬ / "tools"))
from model_evolution_uk import parse_domain  # noqa: E402

XMI = "{http://www.omg.org/spec/XMI/20131001}"
UML = КОРІНЬ / "chapters/ch02/code/frozen-uk/platform.uml"
PUML = Path(sys.argv[1]) if len(sys.argv) > 1 else КОРІНЬ.parent / "figures/specs_puml/ch05/fig5_1_domain_model.puml"

корінь = ET.parse(UML).getroot()
за_ід = {e.get(f"{XMI}id"): e for e in корінь.iter() if e.get(f"{XMI}id")}
типи = {}
for e in корінь.iter("packagedElement"):
    типи[e.get(f"{XMI}type")] = типи.get(e.get(f"{XMI}type"), 0) + 1
класи = {e.get("name"): e for e in корінь.iter("packagedElement")
         if e.get(f"{XMI}type") in ("uml:Class", "uml:DataType", "uml:Enumeration")}

m = parse_domain(PUML)
pu_класи = set(m["classes"]) | set(m["enums"])
print("1. Класифікатори")
print(f"   у platform.uml: {len(класи)} ({', '.join(sorted(класи))})")
print(f"   на рис. 5.7:    {len(pu_класи)}")
print(f"   лише на рис. 5.7: {', '.join(sorted(pu_класи - set(класи))) or '—'}")
print(f"   лише в platform.uml: {', '.join(sorted(set(класи) - pu_класи)) or '—'}")

print("\n2. Атрибути спільних класів (platform.uml ↔ рис. 5.7)")
for k in sorted(set(класи) & set(m["classes"])):
    xa = {a.get("name") for a in класи[k].findall("ownedAttribute") if not a.get("association")}
    pa = set(m["classes"][k])
    if xa != pa:
        print(f"   {k}: лише XMI {sorted(xa - pa) or '—'}; лише рис. 5.7 {sorted(pa - xa) or '—'}")
    else:
        print(f"   {k}: збігаються ({len(xa)})")

print("\n3. Асоціації")
xa = [e.get("name") for e in корінь.iter("packagedElement") if e.get(f"{XMI}type") == "uml:Association"]
print(f"   у platform.uml: {len(xa)} ({', '.join(xa)}); на рис. 5.7: {len(m['assocs'])}")

print("\n4. Що в XMI є окремими властивостями моделі (редагуються в Papyrus як поля), а в PlantUML — лише текстом або ніяк")
лічильник = collections.Counter()
for e in корінь.iter():
    t = e.get(f"{XMI}type") or e.tag
    if e.get(f"{XMI}id"):
        лічильник["xmi:id (ідентичність елемента)"] += 1
    if e.tag in ("lowerValue", "upperValue"):
        лічильник["кратність як елементи LiteralInteger/LiteralUnlimitedNatural"] += 1
    if e.get("aggregation"):
        лічильник["aggregation (composite/shared) на кінці"] += 1
    if e.tag == "ownedEnd":
        лічильник["кінці, якими володіє асоціація (ненавіговані)"] += 1
    if e.get("isDerived"):
        лічильник["isDerived"] += 1
    if e.get("visibility"):
        лічильник["visibility"] += 1
    if e.tag == "elementImport" or e.tag == "packageImport":
        лічильник["імпорт бібліотеки примітивних типів"] += 1
for k, v in лічильник.most_common():
    print(f"   {k}: {v}")
print(f"\n5. Типи packagedElement у XMI: {dict(типи)}")

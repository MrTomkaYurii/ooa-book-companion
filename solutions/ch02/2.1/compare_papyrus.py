"""Exercise 2.1-5 (the automated part). What platform.uml (the model for Papyrus) contains compared with Fig. 5.7.

  python solutions/ch02/2.1/compare_papyrus.py [path_to_fig_5_7.puml]

1) Classifiers, attributes and associations: platform.uml (XMI, Eclipse UML2) ↔ the PlantUML specification of Fig. 5.7.
2) Properties of elements that are separate model fields in XMI but only text or absent in PlantUML
   (these are what Papyrus lets you edit as a model).
Without an argument the canonical domain model chapters/ch02/code/p23/models/domain_v1.puml (Fig. 5.7) is used.
"""
import collections
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from model_evolution import parse_domain  # noqa: E402

XMI = "{http://www.omg.org/spec/XMI/20131001}"
UML = ROOT / "chapters/ch02/code/platform.uml"
PUML = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "chapters/ch02/code/p23/models/domain_v1.puml"

root = ET.parse(UML).getroot()
by_id = {e.get(f"{XMI}id"): e for e in root.iter() if e.get(f"{XMI}id")}
types = {}
for e in root.iter("packagedElement"):
    types[e.get(f"{XMI}type")] = types.get(e.get(f"{XMI}type"), 0) + 1
classes = {e.get("name"): e for e in root.iter("packagedElement")
         if e.get(f"{XMI}type") in ("uml:Class", "uml:DataType", "uml:Enumeration")}

m = parse_domain(PUML)
pu_classes = set(m["classes"]) | set(m["enums"])
print("1. Classifiers")
print(f"   in platform.uml: {len(classes)} ({', '.join(sorted(classes))})")
print(f"   in Fig. 5.7:    {len(pu_classes)}")
print(f"   only in Fig. 5.7: {', '.join(sorted(pu_classes - set(classes))) or '—'}")
print(f"   only in platform.uml: {', '.join(sorted(set(classes) - pu_classes)) or '—'}")

print("\n2. Attributes of the common classes (platform.uml ↔ Fig. 5.7)")
for k in sorted(set(classes) & set(m["classes"])):
    xa = {a.get("name") for a in classes[k].findall("ownedAttribute") if not a.get("association")}
    pa = set(m["classes"][k])
    if xa != pa:
        print(f"   {k}: only XMI {sorted(xa - pa) or '—'}; only Fig. 5.7 {sorted(pa - xa) or '—'}")
    else:
        print(f"   {k}: same ({len(xa)})")

print("\n3. Associations")
xa = [e.get("name") for e in root.iter("packagedElement") if e.get(f"{XMI}type") == "uml:Association"]
print(f"   in platform.uml: {len(xa)} ({', '.join(xa)}); in Fig. 5.7: {len(m['assocs'])}")

print("\n4. Separate model properties in XMI (edited in Papyrus as fields) that are only text or nothing in PlantUML")
counter = collections.Counter()
for e in root.iter():
    t = e.get(f"{XMI}type") or e.tag
    if e.get(f"{XMI}id"):
        counter["xmi:id (element identity)"] += 1
    if e.tag in ("lowerValue", "upperValue"):
        counter["multiplicity as elements LiteralInteger/LiteralUnlimitedNatural"] += 1
    if e.get("aggregation"):
        counter["aggregation (composite/shared) on an end"] += 1
    if e.tag == "ownedEnd":
        counter["ends owned by the association (non-navigable)"] += 1
    if e.get("isDerived"):
        counter["isDerived"] += 1
    if e.get("visibility"):
        counter["visibility"] += 1
    if e.tag == "elementImport" or e.tag == "packageImport":
        counter["import of the primitive type library"] += 1
for k, v in counter.most_common():
    print(f"   {k}: {v}")
print(f"\n5. packagedElement types in XMI: {dict(types)}")

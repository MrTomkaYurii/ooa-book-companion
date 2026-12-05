"""Завдання 2.4-1. Перенесення автомата станів PlantUML → XMI (Eclipse UML2) → назад.

  python solutions/ch02/2.4/sm_xmi.py

Для двох версій автомата Замовлення (рис. 2.14 і v5 з рис. 5.20):
  * будує StateMachine програмою SmToXmi.java і валідує її за метамоделлю;
  * порівнює переходи й дії станів «оригінал ↔ зворотне перетворення» (розбір — tools/sm_exec.py);
  * проганяє той самий сценарій на оригіналі й на відновленій моделі та порівнює журнали;
  * рахує, скільки рядків вихідного файла взагалі не потрапляють у модель.
Файли XMI й відновлені .puml — у теці sm_out/.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ТУТ = Path(__file__).resolve().parent
КОРІНЬ = ТУТ.parents[2]
sys.path.insert(0, str(КОРІНЬ / "tools"))
import sm_exec_uk as sm_exec  # noqa: E402

PLUG = Path(os.environ.get("OOA_TOOLCHAINS", КОРІНЬ.parent / "tools" / "vendor")) / "papyrus/Papyrus/plugins"
ПРЕФІКСИ = ["org.eclipse.uml2.uml_", "org.eclipse.uml2.uml.resources_", "org.eclipse.uml2.common_",
            "org.eclipse.uml2.types_", "org.eclipse.emf.ecore_", "org.eclipse.emf.common_",
            "org.eclipse.emf.ecore.xmi_", "org.eclipse.emf.mapping.ecore2xml_", "org.eclipse.uml2.uml.profile.standard_"]
CP = os.pathsep.join(str(next(p for p in PLUG.glob(pr + "*.jar") if ".source_" not in p.name)) for pr in ПРЕФІКСИ)
ECJ = next(PLUG.glob("org.eclipse.jdt.core.compiler.batch_*.jar"))
ENV = dict(os.environ, JAVA_TOOL_OPTIONS="-Dfile.encoding=UTF-8 -Dstdout.encoding=UTF-8")
OUT = ТУТ / "sm_out"
OUT.mkdir(exist_ok=True)
МОДЕЛІ = {"order_states": КОРІНЬ / "chapters/ch02/code/p23/models/order_states.puml",
          "order_states_v5": КОРІНЬ / "chapters/ch05/code/p54-uk/order_states_v5.puml"}


def to_tsv(name, trans, behav):
    rows = [("N", name)]
    rows += [("B", s, k, v) for s, d in behav.items() for k, v in d.items()]
    rows += [("T", t["src"], t["dst"], t["trigger"], t["guard"], t["effect"]) for t in trans]
    return "".join("\t".join(r) + "\n" for r in rows)


def to_puml(tsv):
    out, name = [], ""
    for row in (line.split("\t") for line in tsv.splitlines() if line):
        if row[0] == "N":
            name = row[1]
        elif row[0] == "B":
            out.append(f"state {row[1]} : {row[2]} / {row[3]}")
        else:
            _, src, dst, trig, guard, eff = row
            label = trig + (f" [{guard}]" if guard else "") + (f" / {eff}" if eff else "")
            out.append(f"{src} --> {dst}" + (f" : {label}" if label else ""))
    return f"@startuml {name}\n" + "\n".join(out) + "\n@enduml\n"


def signature(trans, behav):
    t = {(x["src"], x["dst"], x["trigger"], x["guard"], x["effect"]) for x in trans}
    b = {(s, k, v) for s, d in behav.items() for k, v in d.items()}
    return t, b


def journal(path):
    """Журнал виконання: на кожну подію з моделі, подану по черзі, фіксується стан і всі дії."""
    trans, behav = sm_exec.load(path)
    log = []
    events = [t["trigger"] for t in trans if t["trigger"] and not t["trigger"].startswith("after(")]
    m = sm_exec.Machine(trans, behav, lambda t, msg: log.append(f"{t}: {msg}"))
    first = next(t for t in trans if t["src"] == "[*]")
    m.enter(0, first["dst"])
    for i, ev in enumerate(dict.fromkeys(events), 1):
        m.put(i, ev)
    while m.pool:
        m.step()
    return log


work = Path(tempfile.mkdtemp(prefix="smxmi_"))
r = subprocess.run(["java", "-jar", str(ECJ), "--release", "21", "-encoding", "UTF-8", "-nowarn", "-cp", CP,
                    "-d", str(work / "bin"), str(ТУТ / "SmToXmi.java")], capture_output=True, env=ENV)
if r.returncode:
    sys.exit(r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace"))

for name, src in МОДЕЛІ.items():
    print(f"== {name}  ({src.relative_to(КОРІНЬ).as_posix()})")
    trans, behav = sm_exec.load(src)
    (work / "in.tsv").write_text(to_tsv(name, trans, behav), encoding="utf-8")
    xmi = OUT / f"{name}.uml"
    r = subprocess.run(["java", "-cp", CP + os.pathsep + str(work / "bin"), "SmToXmi", str(work / "in.tsv"),
                        str(xmi), str(work / "back.tsv")], capture_output=True, env=ENV)
    print("\n".join(r.stdout.decode("utf-8", "replace").splitlines()))
    if r.returncode:
        sys.exit(r.stderr.decode("utf-8", "replace"))
    back = OUT / f"{name}_roundtrip.puml"
    back.write_text(to_puml((work / "back.tsv").read_text(encoding="utf-8")), encoding="utf-8")
    t1, b1 = signature(trans, behav)
    t2, b2 = signature(*sm_exec.load(back))
    print(f"5. Переходи: {len(t1)} → {len(t2)}, відмінностей {len(t1 ^ t2)}; "
          f"дії й відкладені події станів: {len(b1)} → {len(b2)}, відмінностей {len(b1 ^ b2)}")
    j1, j2 = journal(src), journal(back)
    print(f"6. Виконання того самого сценарію: записів {len(j1)} і {len(j2)}, журнали "
          + ("збігаються" if j1 == j2 else "РІЗНЯТЬСЯ"))
    lines = src.read_text(encoding="utf-8").splitlines()
    comments = [l for l in lines if l.lstrip().startswith("'")]
    look = [l for l in lines if l.startswith(("skinparam", "hide"))]
    kept = back.read_text(encoding="utf-8")
    print(f"7. Не потрапили в XMI: рядків коментарів {len(comments)} (з посиланнями на ADR/СВ: "
          f"{sum(('ADR' in l) or ('СВ-' in l) for l in comments)}), рядків оформлення {len(look)}")
    for t in sorted(t1):
        if ";" in t[4]:
            print(f"   увага: ефект «{t[4]}» збережено одним непрозорим OpaqueBehavior (дві дії не розрізняються)")
            break
    xml = xmi.read_text(encoding="utf-8")
    print(f"8. У XMI: TimeEvent {xml.count('uml:TimeEvent')}, SignalEvent {xml.count('uml:SignalEvent')}, "
          f"OpaqueExpression {xml.count('uml:OpaqueExpression')}, OpaqueBehavior {xml.count('uml:OpaqueBehavior')}")

"""Exercise 2.4-1. Transfer a PlantUML state machine → XMI (Eclipse UML2) → back.

  python solutions/ch02/2.4/sm_xmi.py

For two versions of the Order state machine (Fig. 2.14 and v5 of Fig. 5.20):
  * builds a StateMachine with SmToXmi.java and validates it against the metamodel;
  * compares transitions and state actions "original ↔ reverse transformation" (parsing by tools/sm_exec.py);
  * runs the same scenario on the original and the restored model and compares the logs;
  * counts how many lines of the source file do not get into the model at all.
XMI files and restored .puml files are in sm_out/.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import sm_exec  # noqa: E402

PLUG = Path(os.environ.get("OOA_TOOLCHAINS", ROOT.parent / "tools" / "vendor")) / "papyrus/Papyrus/plugins"
PREFIXES = ["org.eclipse.uml2.uml_", "org.eclipse.uml2.uml.resources_", "org.eclipse.uml2.common_",
            "org.eclipse.uml2.types_", "org.eclipse.emf.ecore_", "org.eclipse.emf.common_",
            "org.eclipse.emf.ecore.xmi_", "org.eclipse.emf.mapping.ecore2xml_", "org.eclipse.uml2.uml.profile.standard_"]
CP = os.pathsep.join(str(next(p for p in PLUG.glob(pr + "*.jar") if ".source_" not in p.name)) for pr in PREFIXES)
ECJ = next(PLUG.glob("org.eclipse.jdt.core.compiler.batch_*.jar"))
ENV = dict(os.environ, JAVA_TOOL_OPTIONS="-Dfile.encoding=UTF-8 -Dstdout.encoding=UTF-8")
OUT = HERE / "sm_out"
OUT.mkdir(exist_ok=True)
MODELS = {"order_states": ROOT / "chapters/ch02/code/p23/models/order_states.puml",
          "order_states_v5": ROOT / "chapters/ch05/code/p54/order_states_v5.puml"}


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
    """Execution log: for every event of the model, sent in turn, the state and all actions are recorded."""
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
                    "-d", str(work / "bin"), str(HERE / "SmToXmi.java")], capture_output=True, env=ENV)
if r.returncode:
    sys.exit(r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace"))

for name, src in MODELS.items():
    print(f"== {name}  ({src.relative_to(ROOT).as_posix()})")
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
    print(f"5. Transitions: {len(t1)} → {len(t2)}, differences {len(t1 ^ t2)}; "
          f"state actions and deferred events: {len(b1)} → {len(b2)}, differences {len(b1 ^ b2)}")
    j1, j2 = journal(src), journal(back)
    print(f"6. Running the same scenario: records {len(j1)} and {len(j2)}, logs "
          + ("match" if j1 == j2 else "DIFFER"))
    lines = src.read_text(encoding="utf-8").splitlines()
    comments = [l for l in lines if l.lstrip().startswith("'")]
    look = [l for l in lines if l.startswith(("skinparam", "hide"))]
    kept = back.read_text(encoding="utf-8")
    print(f"7. Not carried into XMI: comment lines {len(comments)} (referring to ADR/SR: "
          f"{sum(('ADR' in l) or ('SR-' in l) for l in comments)}), styling lines {len(look)}")
    for t in sorted(t1):
        if ";" in t[4]:
            print(f"   note: the effect '{t[4]}' is stored as one opaque OpaqueBehavior (the two actions are not distinguished)")
            break
    xml = xmi.read_text(encoding="utf-8")
    print(f"8. In XMI: TimeEvent {xml.count('uml:TimeEvent')}, SignalEvent {xml.count('uml:SignalEvent')}, "
          f"OpaqueExpression {xml.count('uml:OpaqueExpression')}, OpaqueBehavior {xml.count('uml:OpaqueBehavior')}")

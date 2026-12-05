"""Завдання 6.3-6. Тестові випадки PSSM 1.0 у книжковому інструменті tools/hsm.py.

  python solutions/ch06/6.3/pssm_cases.py

Моделі перемальовано з рисунків специфікації (https://www.omg.org/spec/PSSM/1.0/, розділи 9.3.4 і 9.3.16).
Крапку в іменах станів замінено на «_». У модель внесено лише ті дії, що входять до еталонної траси
(дії testEnd траса не містить). Кожен випадок виконується двічі: інструментом без змін і класом PssmRun,
де за правилами PSSM змінено лише вибір переходів (метод enabled).
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")
import hsm_uk as hsm  # noqa: E402
from pssm_run import PssmRun  # noqa: E402

CASES = {}


def case(name, events, expected, body):
    CASES[name] = (events.split(), expected, "@startuml\n[*] --> wait\n" + body.strip() + "\n@enduml\n")


case("Deferred 001", "Start Continue AnotherSignal Pending",
     "S1(exit) S2(entry) T4 S3(entry)", """
wait --> S1 : Start
S1 : exit / x
S1 : defer / Continue
S1 --> S2 : AnotherSignal
S2 : entry / e
S2 --> S3 : Continue / T4
S2 --> S3 : Pending / T5
S3 : entry / e
S3 --> [*]
""")

case("Deferred 002", "Start Continue AnotherSignal Continue",
     "S1(exit) T4 S2(entry) T6 S3(entry)", """
wait --> S1 : Start
S1 : exit / x
S1 : defer / Continue
S1 --> S2 : AnotherSignal / T3
S1 --> S2 : Continue / T4
S2 : entry / e
S2 --> S3 : Continue / T5
S2 --> S3 : AnotherSignal / T6
S3 : entry / e
S3 --> [*]
""")

case("Deferred 003", "Start Continue Continue AnotherSignal Pending",
     "S1_1_1(exit) T1.1.2 S1_1(exit) T1.2 S1_2(exit) T1.3", """
wait --> S1 : Start
state S1 {
  [*] --> S1_1
  state S1_1 {
    [*] --> S1_1_1
    S1_1_1 --> [*] : Continue / T1.1.2
    S1_1_1 : exit / x
  }
  S1_1 : exit / x
  S1_1 : defer / Continue, AnotherSignal
  S1_1 --> S1_2 : Pending / T1.2
  S1_2 : exit / x
  S1_2 --> [*] : Continue / T1.3
}
S1 --> [*] : AnotherSignal
""")

case("Deferred 004-A", "Start Continue Pending AnotherSignal",
     "S1_1(exit) T1.2 S2_1(exit) T2.2 S1(exit) T4", """
wait --> S1 : Start
state S1 {
  [*] --> S1_1
  S1_1 --> [*] : Pending / T1.2
  S1_1 : exit / x
  S1_1 : defer / Continue
  --
  [*] --> S2_1
  S2_1 --> [*] : Continue / T2.2
  S2_1 : exit / x
}
S1 : exit / x
S1 --> end : Continue / T3
S1 --> end : AnotherSignal / T4
end --> [*]
""")

case("Deferred 004-B", "Start AnotherSignal Continue Pending",
     "S1_1_1(exit) T1.1.2 S1_1(exit) S2_1(exit) T2.2 S1(exit)", """
wait --> S1 : Start
state S1 {
  [*] --> S1_1
  state S1_1 {
    [*] --> S1_1_1
    S1_1_1 --> [*] : Continue / T1.1.2
    S1_1_1 : exit / x
    S1_1_1 : defer / AnotherSignal
  }
  S1_1 : exit / x
  S1_1 --> [*]
  --
  [*] --> S2_1
  S2_1 --> [*] : AnotherSignal / T2.2
  S2_1 --> [*] : Pending / T2.3
  S2_1 : exit / x
}
S1 : exit / x
S1 --> [*]
""")

# Дія exit стану S1 у цьому тесті надсилає машині ще один Pending. Інструмент так не вміє,
# тому другий Pending додано в кінець сценарію (у пулі PSSM він опиняється так само після першого).
case("Deferred 005", "Start Continue AnotherSignal Pending Pending",
     "T3 S2(entry) T4 S2(entry) T5 S2(entry)", """
wait --> S1 : Start
S1 : defer / Continue, AnotherSignal
S1 --> S2 : Pending / T3
S2 : entry / e
S2 --> S2 : Continue / T4
S2 --> S2 : AnotherSignal / T5
S2 --> [*] : Pending
""")

case("Event 016-A", "Start Continue Continue", "T1.2 T3", """
wait --> S1 : Start
state S1 {
  [*] --> S1_1
  S1_1 --> [*] : Continue / T1.2
}
S1 --> S2 : Continue / T3
S2 --> [*]
""")

case("Event 016-B", "Start Continue Continue Continue",
     "T1.2 T2.1.2 T2.2.2 S2_1(exit) T2.2 S1_2(exit) S1(exit)", """
wait --> S1 : Start
state S1 {
  [*] --> S1_1
  S1_1 --> S1_2 : Continue / T1.2
  S1_1 --> S1_2 : Continue / T1.3
  S1_2 : exit / x
  --
  [*] --> S2_1
  state S2_1 {
    [*] --> S2_1_1
    S2_1_1 --> [*] : Continue / T2.1.2
    --
    [*] --> S2_2_1
    S2_2_1 --> [*] : Continue / T2.2.2
  }
  S2_1 : exit / x
  S2_1 --> S2_2 : Continue / T2.2
  S2_1 --> S2_2 : Continue / T2.3
  S2_1 --> S2_2 : Continue / T2.4
}
S1 : exit / x
S1 --> [*] : Continue
""")


def trace(run):
    out = []
    for entry in run.events_log:
        for action in entry["дії"]:
            head, tail = action.split("/", 1)
            if head.startswith(("entry ", "exit ")):
                kind, state = head.split(" ", 1)
                out.append(f"{state}({kind})")
            else:
                out.append(tail)
    return " ".join(out)


def execute(cls, path, events):
    run = cls(hsm.Machine(path))
    run.start()
    for time, event in enumerate(events, 1):
        run.dispatch(event)
    return run


def main():
    folder = HERE / "pssm"
    folder.mkdir(exist_ok=True)
    score = {hsm.Run: 0, PssmRun: 0}
    for name, (events, expected, text) in CASES.items():
        path = folder / (name.replace(" ", "_") + ".puml")
        path.write_text(text, encoding="utf-8", newline="\n")
        machine = hsm.Machine(path)
        assert not machine.errors, (name, machine.errors)
        path.with_suffix(".json").write_text(
            json.dumps({"назва": name, "події": [[i, e] for i, e in enumerate(events)]}, ensure_ascii=False) + "\n",
            encoding="utf-8", newline="\n")
        print(f"== {name}: {', '.join(events)}")
        print(f"   еталон PSSM : {expected}")
        for cls, label in ((hsm.Run, "hsm.py      "), (PssmRun, "PssmRun     ")):
            got = trace(execute(cls, path, events))
            score[cls] += got == expected
            print(f"   {label}: {got}   {'ЗБІГ' if got == expected else 'РОЗБІЖНІСТЬ'}")
    print(f"Підсумок з {len(CASES)}: hsm.py — {score[hsm.Run]}, PssmRun — {score[PssmRun]}")


if __name__ == "__main__":
    main()

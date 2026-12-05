# Companion repository: *Object-Oriented Analysis — Verifiable UML and OCL Models in the Era of Large Language Models*

This repository accompanies a two-volume Ukrainian textbook-monograph on object-oriented analysis (OOA) with UML 2.5.1 and OCL. It contains:

- **the book project by chapter** — the models of the running case study, the verification tools and the saved outputs on which the book's tables and figures are based;
- **worked solutions to the book's 205 practical exercises** (197 solved; 3 more have only a protocol and 5 are not done).

The running case is a food ordering and delivery platform. Its domain model evolves from a canonical version to v7, and each version is triggered by a concrete check (model rules, state-machine execution, OCL validation, traceability, LLM-generated artefacts).

## Branches and languages

| Branch | Language | Contents |
| --- | --- | --- |
| `main` | English | English documentation and solution texts (see *Translation status*) |
| [`uk`](../../tree/uk) | Ukrainian | Full Ukrainian version, matching the book |

Identifiers in code and models (`Замовлення` = Order, `Гроші` = Money, `Оплата` = Payment, …) are kept in Ukrainian on both branches so that they match the listings in the book. The same applies to **code comments, tool output, scenario files, use case specifications, ADRs and other files that the tools read**: translating them would break the match with the book or the parsers.

**Translation in progress.** The code is being translated into English; inputs of the LLM experiments stay Ukrainian so that the recorded runs (`runs/` folders) are scored as in the book: the runs themselves, the reference models and the checker variants used to score them. Frozen copies of checkers that have an English version are in `frozen-uk/` folders (`tools/frozen-uk/` and `chapters/ch02/code/frozen-uk/`, the Ukrainian chapter 2 models that later chapters and solutions still use). Chapter 2 code, models and figure sources are translated, except the corpus statistics, modeling profile and tool-criteria files read by shared tools that are not yet translated.

## Layout

```
chapters/            the book project, one folder per chapter
  ch01 … ch09/
    README.md        sections of the chapter and the tools used
    code/            models (.puml, .ocl, .uml), tools (.py, .java), saved runs (*_output.txt)
    figures/         PlantUML sources of the chapter's UML figures
tools/               tools shared by several chapters
solutions/           solutions to the practical exercises
  ch01 … ch09/
    X.Y.md           exercises of section X.Y with solutions, commands and real tool output
    X.Y/             models, scripts and outputs used by the solutions
```

Core tools:

| Tool | What it checks | Chapters |
| --- | --- | --- |
| `tools/check_domain_model.py` | analysis-level domain model rules (no operations, visibility, navigability, foreign keys) | 1–5, 9 |
| `tools/trace_check.py` | traceability analysis model → design model → code | 1, 8 |
| `tools/sm_exec.py` | executable state machines, state × event matrix | 3–6 |
| `tools/model_ci.py`, `tools/model_diff.py` | model CI pipeline, semantic diff of model versions | 2, 3, 6, 9 |
| `tools/ssd_check.py`, `tools/ocl_mini.py` | system sequence diagrams and contracts, minimal OCL interpreter | 6–8 |
| `tools/model_evolution.py` | change classification and consistency after model evolution | 5, 6, 8 |
| `chapters/ch07/code/p73/model_validate.py`, `gen_checks.py` | consistency, reachability, coverage; generated checks | 7, 8 |
| `chapters/ch08/code/p81/grasp_check.py` | GRASP responsibility-assignment rules К1, П1, Т1, Е1, З1 | 8, 9 |
| `chapters/ch08/code/p83/consistency.py` | model–code consistency at three levels | 8, 9 |

## Requirements

- **Python 3.11+.** The Python tools use only the standard library.
- **Java 17+** with Eclipse UML2 and Eclipse OCL from the [Papyrus](https://eclipse.dev/papyrus/) distribution — for the `*.java` programs of chapters 2–4 and 7 (metamodel validation, OCL engine, ALF).
- **PlantUML** (`plantuml.jar`) — to render diagrams.
- Optional, for the six-language comparison in section 1.3: .NET 10, Node.js 22+, Kotlin 2, Rust.
- **Ollama** with `qwen3:14b` — only for the LLM experiments (sections 7.4, 8.3, 9.1, 9.2). The run logs used in the book are stored in `runs/` folders, so the evaluation can be repeated without calling a model.

Third-party toolchains are not included. Scripts look for them in the folder given by the `OOA_TOOLCHAINS` environment variable, or in `../tools/vendor` (the layout of the book project). Expected layout: `papyrus/Papyrus/plugins/`, `plantuml.jar`, `kotlin_dl/kotlinc/`, `rust/cargo/bin/`, `mermaid/`.

```
export OOA_TOOLCHAINS=/opt/toolchains          # bash
$env:OOA_TOOLCHAINS = "D:\toolchains"          # PowerShell
```

Examples:

```
python tools/check_domain_model.py chapters/ch05/code/p54/domain_v4.puml
python tools/sm_exec.py chapters/ch03/code/order_states_exec_v2.puml
python chapters/ch01/code/p13/run_all.py
python solutions/ch01/1.4/test_uc5.py
```

## Solutions

Each `solutions/chNN/X.Y.md` gives the exercise, its solution and, where relevant, the commands and the actual output of the tools. Exercises are of three kinds:

- **analytical**: reasoning and models in textual notation;
- **tool-based**: modified models or scripts with real tool output (tests, mutation analysis, traceability reports);
- **LLM experiments**: run with the local model `qwen3:14b`; the prompts, parameters and raw answers are stored in `runs/` folders, so the evaluation can be repeated without calling a model. The results describe that model and those prompts only.

Solutions are examples rather than the only correct answers. Where an exercise admits several solutions, the criteria for comparing them are explained. Anything that was not executed or not verified is stated in the solution itself.

Shared helpers are in `solutions/common/`: running Java on the Papyrus libraries, a local LLM client with a response cache, and a check of Structurizr DSL descriptions with the official CLI (the CLI itself is not part of the repository).

Exercise status (section 2.5 has no exercises):

| Exercises | Status | What is missing |
| --- | --- | --- |
| 2.4-3, 3.1-4 | protocol only | the Papyrus GUI |
| 5.1-1 | protocol only | an interview with a person |
| 7.4-1, 8.3-1 | not done | a second (larger or cloud) model |
| 9.1-7 | not done | a session with a person |
| 9.3-2 | not done | the SysML v2 Pilot Implementation |
| 9.3-6 | not done | a low-code platform |

The rest are solved; departures from the exercise and limitations (few runs, some checks done by hand) are stated with each solution.

## Translation status

| Part | Status |
| --- | --- |
| This README and the chapter READMEs | translated |
| all solution files, `solutions/ch01` … `solutions/ch09` | translated |

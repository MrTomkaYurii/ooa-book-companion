# Companion repository: *Object-Oriented Analysis — Verifiable UML and OCL Models in the Era of Large Language Models*

This repository accompanies a two-volume Ukrainian textbook-monograph on object-oriented analysis (OOA) with UML 2.5.1 and OCL. It contains:

- **the book project by chapter** — the models of the running case study, the verification tools and the saved outputs on which the book's tables and figures are based;
- **worked solutions to the book's 205 practical exercises** (in progress, chapter by chapter).

The running case is a food ordering and delivery platform. Its domain model evolves from a canonical version to v7, and each version is triggered by a concrete check (model rules, state-machine execution, OCL validation, traceability, LLM-generated artefacts).

## Branches and languages

| Branch | Language | Contents |
| --- | --- | --- |
| `main` | English | English documentation; translation of the solutions and comments is in progress |
| [`uk`](../../tree/uk) | Ukrainian | Full Ukrainian version, matching the book |

Identifiers in code and models (`Замовлення` = Order, `Гроші` = Money, `Оплата` = Payment, …) are kept in Ukrainian on both branches so that they match the listings in the book.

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
| `chapters/ch08/code/p81/grasp_check.py` | GRASP responsibility-assignment rules | 8, 9 |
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

Each `solutions/chNN/X.Y.md` gives the solution and, where relevant, the commands and the actual output of the tools. Exercises are of three kinds:

- **analytical** — reasoning and models in textual notation;
- **tool-based** — modified models or scripts with real tool output (tests, mutation checks, traceability reports);
- **LLM experiments** — protocol, prompt, evaluation criteria and a calibrated checker. The result of a particular run depends on the model, so the solution shows how to evaluate it rather than a "correct" LLM answer.

Where a solution could not be verified in the authoring environment (a compiler or an LLM was not available), this is stated explicitly in the solution.

Status: chapter 1 (sections 1.1–1.4, 24 exercises) is complete; chapters 2–9 are in progress.

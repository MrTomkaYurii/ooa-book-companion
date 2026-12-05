# Chapter 8. From the analysis model to design

Artefacts of the running case (a food ordering and delivery platform) and the software tools of the chapter. Solutions to the practical exercises are in [`solutions/ch08`](../../solutions/ch08/).

## Sections

- 8.1. Responsibility assignment: GRASP on the running case
- 8.2. From contracts and OCL to code: assertions, tests and oracles
- 8.3. Model–code consistency; large language models in the transition from analysis to design
- 8.4. Research 2022–2026: responsibility assignment, transition to code and consistency with LLMs

## Language of the files

The code is in English. `llm_design.py` and `llm_refactor.py` are experiments with a language model. The scripts are in English but have not been run with a model in English yet (`tools/rerun_llm.py`); the recorded Ukrainian runs are on the `uk` branch.

## Contents of `code/`

- `p81/` — 28 files (section 8.1)
  - `grasp_check.py` — Section 8.1. Checks responsibility assignment (GRASP) in design interactions of system operations.
  - `refs.py` — Numbering of citations [@key] in the parts of 8.1 following the alphabetical reference list (DSTU 8302:2015).
- `p82/` — 9 files (section 8.2)
  - `checks.py` — Section 8.2. Postconditions and invariants of the analysis model (contracts_v6.ct, delivery_v7.ocl) as code checks.
  - `delivery.py` — Section 8.2. Python implementation of design v2 (section 8.1) of the delivery platform.
  - `extra_tests.py` — Section 8.2. Complementary checks added for surviving mutants (oracle D = C + these checks).
  - `mutate.py` — Section 8.2. Mutation analysis of delivery.py with three oracles.
  - `refs.py` — Numbering of citations [@key] in the parts of 8.2 following the alphabetical reference list (DSTU 8302:2015).
  - `run_cases.py` — Section 8.2. Runs the 94 checks generated from the analysis model (section 7.3) against delivery.py.
- `p83/` — 76 files (section 8.3)
  - `consistency.py` — Section 8.3. Consistency check of the analysis model, the design and the code.
  - `llm_design.py` — Section 8.3. Responsibility assignment by an LLM, checked with grasp_check.py (8.1).
  - `llm_refactor.py` — Section 8.3. Code refactoring by an LLM with three oracles: tests, mutation, consistency with the model.
  - `refs.py` — Numbering of citations [@key] in the parts of 8.3 following the alphabetical reference list (DSTU 8302:2015).

Other files (`.puml`, `.ocl`, `.uml`, `.json`, `.csv`, `*_output.txt`) are the case models and the saved run results the book refers to.

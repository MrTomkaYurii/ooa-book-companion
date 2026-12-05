# Chapter 7. Constraints and semantics: OCL

Artefacts of the running case (a food ordering and delivery platform) and the software tools of the chapter. Solutions to the practical exercises are in [`solutions/ch07`](../../solutions/ch07/).

## Sections

- 7.1. The OCL language: types, navigation, collections
- 7.2. Invariants, pre- and postconditions, derived values
- 7.3. Model validation and generation of checks
- 7.4. Generating OCL with large language models
- 7.5. Research 2022–2026: OCL generation, oracles and model checking

## Language of the files

`p71/`–`p73/` are in English. `p74/` is a recorded experiment with a language model on the **Ukrainian** model and specifications (its prompts and answers cannot be translated without re-running it), so it stays **for Ukrainian text** and reads the frozen copies `p71-uk/`–`p73-uk/`.

## Contents of `code/`

- `p71/` — 17 files (section 7.1)
  - `OclTypeCheck.java` — Section 7.1. Type checking the case's OCL expressions with the reference engine Eclipse OCL (from Papyrus).
  - `contracts_to_ocl.py` — Section 7.1. Pre- and postconditions of the 6.2 contracts as an OCL document for type checking.
  - `run_ocl.py` — Section 7.1 (a copy of run_meta.py from 3.1). Compiles and runs Eclipse UML2 programs.
- `p72/` — 26 files (section 7.2)
  - `contract_strength.py` — Section 7.2. Analysis of contract strength by mutating effects.
  - `inv_matrix.py` — Section 7.2. The “operation × invariant” preservation matrix.
- `p73/` — 24 files (section 7.3)
  - `gen_checks.py` — Section 7.3. Generates checks from the validated analysis model (contracts v6, constraints v7).
  - `gen_eval.py` — Section 7.3. How well the generated checks detect implementation defects.
  - `model_validate.py` — Section 7.3. Validation of the analysis model: snapshot space, reachability by contracts, check generation.
  - `regress_v6.py` — Section 7.3. Tests generated from model v7 / contracts v6 run on the previous version (constraints v6, contracts v5).
- `p74/` — 35 files (section 7.4)
  - `analyze.py` — Section 7.4. Summary analysis of the experiment (eval_summary.json and the runs/ logs).
  - `ocl_llm.py` — Section 7.4. OCL generation with a large language model and its verification.

Other files (`.puml`, `.ocl`, `.uml`, `.json`, `.csv`, `*_output.txt`) are the case models and the saved run results the book refers to.

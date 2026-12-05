# Chapter 9. Large language models in object-oriented analysis: synthesis and outlook

Artefacts of the running case (a food ordering and delivery platform) and the software tools of the chapter. Solutions to the practical exercises are in [`solutions/ch09`](../../solutions/ch09/).

## Sections

- 9.1. A large language model as the analyst's assistant: an end-to-end pipeline
- 9.2. Evaluating LLM modelling assistants: references, oracles, datasets
- 9.3. Outlook: SysML v2, digital twins, MDE and low-code

## Language of the files

The code is in English. `p91/pipeline_demo.py` and `p92/eval_study.py` are experiments with a language model. The scripts are in English but have not been run with a model in English yet (`tools/rerun_llm.py`); the recorded Ukrainian runs are on the `uk` branch.

## Contents of `code/`

- `p91/` — 29 files (section 9.1)
  - `pipeline_demo.py` — Section 9.1. The end-to-end pipeline on the new requirement SR-P1 (“promo code”).
  - `refs.py` — Numbering of citations [@key] in the parts of 9.1 following the alphabetical reference list (DSTU 8302:2015).
- `p92/` — 13 files (section 9.2)
  - `eval_study.py` — Section 9.2. How to evaluate an LLM modelling assistant: similarity metrics, LLM judge and oracle.
  - `refs.py` — Numbering of citations [@key] in the parts of 9.2 following the alphabetical reference list (DSTU 8302:2015).
- `p93/` — 9 files (section 9.3)
  - `refs.py` — Numbering of citations [@key] in the parts of 9.3 following the alphabetical reference list (DSTU 8302:2015).
  - `twin_monitor.py` — Section 9.3.4. The “delivery twin” monitor: the analysis model (state machine v6) at run time.
  - `uml2sysml.py` — Section 9.3. Experiment: the case analysis model (UML 2.5.1 + OCL 2.4) to SysML v2 textual notation.

Other files (`.puml`, `.ocl`, `.uml`, `.json`, `.csv`, `*_output.txt`) are the case models and the saved run results the book refers to.

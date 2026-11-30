# Chapter 6. Behaviour analysis

Artefacts of the running case (a food ordering and delivery platform) and the software tools of the chapter. Solutions to the practical exercises are in [`solutions/ch06`](../../solutions/ch06/).

## Sections

- 6.1. Activity diagrams and their relation to BPMN
- 6.2. System sequence diagrams and operation contracts
- 6.3. State machines and precise PSSM semantics
- 6.4. Generating behaviour models with LLMs
- 6.5. Research 2022–2026: semantics and generation of behaviour models

## Contents of `code/`

- `p61/` — 15 files (section 6.1)
- `p62/` — 34 files (section 6.2)
- `p63/` — 25 files (section 6.3)
- `p64/` — 20 files (section 6.4)
  - `higher_order.py` — Section 6.4. Second-order mutants for state machine v6: does one defect mask another?
  - `mutate_behavior.py` — Section 6.4. Mutation score of the oracles for LLM-generated behaviour models.

Other files (`.puml`, `.ocl`, `.uml`, `.json`, `.csv`, `*_output.txt`) are the case models and the saved run results the book refers to.

# Chapter 4. Requirements and use cases

Artefacts of the running case (a food ordering and delivery platform) and the software tools of the chapter. Solutions to the practical exercises are in [`solutions/ch04`](../../solutions/ch04/).

## Sections

- 4.1. Requirements engineering for OOA (ISO/IEC/IEEE 29148)
- 4.2. Use case diagrams: semantics and pragmatics
- 4.3. Use case specifications and user stories: the running case
- 4.4. Automated derivation of models from requirements: NLP and LLMs
- 4.5. Research 2022–2026: requirements, use cases and automated model derivation

## Contents of `code/`

- `p41/` — 6 files (section 4.1)
- `p42/` — 21 files (section 4.2)
  - `UseCaseModel.java` — Section 4.2. The use case model as an instance of the UML 2.5.1 metamodel (Eclipse UML2 from Papyrus).
  - `run_uml.py` — Section 4.2. Compiles and runs Eclipse UML2 programs (libraries from the Papyrus distribution).
- `p43/` — 16 files (section 4.3)
- `p44/` — 20 files (section 4.4)
  - `mutate_domain.py` — Section 4.4. Mutation score of the “oracles” for generated domain models.

Other files (`.puml`, `.ocl`, `.uml`, `.json`, `.csv`, `*_output.txt`) are the case models and the saved run results the book refers to.

## Experiments on Ukrainian text

The experiments of sections 4.4 analyse **Ukrainian** text: their language rules work with Ukrainian morphology, and the numbers in the book come from these runs. Their input data therefore stays in Ukrainian (`code/p43-uk/`, `../ch02/code/frozen-uk/`); program messages are in English.

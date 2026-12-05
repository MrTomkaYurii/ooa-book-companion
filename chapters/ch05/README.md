# Chapter 5. Domain modelling

Artefacts of the running case (a food ordering and delivery platform) and the software tools of the chapter. Solutions to the practical exercises are in [`solutions/ch05`](../../solutions/ch05/).

## Sections

- 5.1. The domain, expert knowledge and the project glossary
- 5.3. Ubiquitous language, bounded contexts and strategic design in DDD
- 5.4. Evolution and refactoring of the domain model; repairing inconsistencies
- 5.5. Research 2022–2026: domain knowledge, models, DDD and evolution
- 5.2. The domain model: concepts, attributes, associations

## Contents of `code/`

- `p51/` — 8 files (section 5.1)
- `p54/` — 28 files (section 5.4)

Other files (`.puml`, `.ocl`, `.uml`, `.json`, `.csv`, `*_output.txt`) are the case models and the saved run results the book refers to.

## Experiments on Ukrainian text

The experiments of sections 5.1 analyse **Ukrainian** text: their language rules work with Ukrainian morphology, and the numbers in the book come from these runs. Their input data therefore stays in Ukrainian (`code/p51/`, the inputs of section 4.4); program messages are in English.

`code/p54/` (section 5.4) is English; its `glossary_links_*.csv` hold only terms and model elements. The full glossary check of version 3 and the grounding of model v4 are experiments on Ukrainian text and stay in `code/p54-uk/`.

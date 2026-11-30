# Chapter 2. Models and modelling in the software life cycle

Artefacts of the running case (a food ordering and delivery platform) and the software tools of the chapter. Solutions to the practical exercises are in [`solutions/ch02`](../../solutions/ch02/).

## Sections

- 2.1. The notion of a model, abstraction levels, the MDA approach
- 2.2. How UML is used in practice: empirical data
- 2.3. Modelling in agile processes and DevOps: models as code
- 2.4. Modelling tools: a comparative analysis
- 2.5. Research 2022–2026: modelling in practice, in agile processes, and tools

## Contents of `code/`

- `BuildModel.java` — Section 2.1. The domain model as an instance of the UML metamodel (Eclipse UML2 / EMF).
- `generated_domain.py` — Generated from platform.uml by a model-to-text transformation (section 2.1).
- `run_model.py` — Section 2.1. Compiles and runs BuildModel.java with the Eclipse UML2/EMF libraries from Papyrus.
- `p23/` — 26 files (section 2.3)
  - `order.py` — Order life cycle (implementation of the state machine models/order_states.puml).
  - `test_order.py` — Order life cycle tests: check that the code behaves like the state machine order_states.puml.
- `p24/` — 19 files (section 2.4)
  - `PumlToXmi.java` — Section 2.4. Tool interoperability: the domain model from PlantUML (via an intermediate TSV).
  - `XmiCompare.java` — Section 2.4. Semantic comparison of two XMI models with EMF Compare (from the Papyrus distribution).
  - `XmiEdit.java` — Section 2.4. Incremental editing of a model in XMI the way a modelling tool (Papyrus) does it.
  - `run_interop.py` — Section 2.4. Tool interoperability experiment on one domain model (versions 1 and 2).

Other files (`.puml`, `.ocl`, `.uml`, `.json`, `.csv`, `*_output.txt`) are the case models and the saved run results the book refers to.

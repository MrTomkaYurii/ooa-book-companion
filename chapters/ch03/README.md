# Chapter 3. The family of OMG standards

Artefacts of the running case (a food ordering and delivery platform) and the software tools of the chapter. Solutions to the practical exercises are in [`solutions/ch03`](../../solutions/ch03/).

## Sections

- 3.1. UML 2.5.1 architecture: metamodel, MOF, XMI, profiles, 14 diagram kinds
- 3.2. OCL 2.4: purpose and place in the ecosystem
- 3.3. Executable models: fUML, ALF, PSSM
- 3.4. ISO/IEC/IEEE 42010:2022 and the C4 model in architecture documentation
- 3.5. Research 2022–2026: profiles, OCL, executable models and architecture documentation

## Contents of `code/`

- `AlfCheck.java` — Section 3.3. Parsing ALF texts with the Papyrus parser (Xtext, without a GUI).
- `MetaIntrospect.java` — Section 3.1. Exploring the UML 2.5.1 metamodel as implemented in Eclipse UML2 (level M2).
- `OclDemo.java` — Section 3.2. OCL on the running case with Eclipse OCL (from the Papyrus distribution).
- `OclProbe.java`
- `ProfileDemo.java` — Section 3.1. A UML profile for the running case: tactical DDD stereotypes (section 5.3).
- `compare_semantics.py` — Section 3.3. Compares the semantics of the model (sm_exec.py, PSSM-like) with the code order.py (section 2.3).
- `ocl_to_python.py` — Section 3.2. Manual translation of the OCL invariants (delivery.ocl) into Python, checked on the same data.
- `run_meta.py` — Section 3.1. Compiles and runs Eclipse UML2 programs (libraries from the Papyrus distribution).
- `alf/` — 4 files
- `arch/` — 18 files

Other files (`.puml`, `.ocl`, `.uml`, `.json`, `.csv`, `*_output.txt`) are the case models and the saved run results the book refers to.

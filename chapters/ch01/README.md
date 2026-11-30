# Chapter 1. The object-oriented paradigm today

Artefacts of the running case (a food ordering and delivery platform) and the software tools of the chapter. Solutions to the practical exercises are in [`solutions/ch01`](../../solutions/ch01/).

## Sections

- 1.1. Evolution of programming paradigms and the place of the object-oriented approach
- 1.2. Principles of the object approach: abstraction, encapsulation, inheritance, polymorphism, composition
- 1.3. The object approach in multi-paradigm languages (Java, C#, Kotlin, TypeScript, Python, Rust)
- 1.4. OOA, OOD and programming: boundaries, artefacts, transitions between them
- 1.5. Research 2023–2026: large language models and the object approach

## Contents of `code/`

- `extension_test.py` — Check of change A (listing 1.6): the rule “15 % off the product of the day” in the object and functional versions.
- `order_functional.py` — Functional version: immutable data, pure functions, rules are higher-order functions.
- `order_oop.py` — Object version: data and behaviour combined in classes; rules are polymorphic objects.
- `order_procedural.py` — Procedural version: data are dictionaries, behaviour is separate functions changing shared state.
- `p12_couriers_compare.py` — Section 1.2. Comparison of two courier designs: identical results, different cost of change.
- `p12_couriers_composition.py` — Section 1.2. Couriers: the same two dimensions through composition and delegation.
- `p12_couriers_inheritance.py` — Section 1.2. Couriers: variation along two dimensions through inheritance (subclass explosion).
- `p12_encapsulation.py` — Section 1.2. Encapsulation: an “anaemic” order versus an order that guards its invariants.
- `p12_lsp.py` — Section 1.2. Liskov substitution principle: a violation in the payment hierarchy and its fix.
- `run_all.py` — Runs three versions on the same data and checks that the results match.
- `p13/` — 9 files (section 1.3)
  - `Order.java` — Section 1.3. A fragment of the case in Java 21 (record, sealed interface, pattern switch).
  - `order.py` — Section 1.3. A fragment of the case in Python 3.12+ (dataclass, Protocol, Enum, match).
  - `run_all.py` — Section 1.3. Compiles and runs six implementations of the case fragment and compares their output.
- `p14/` — 13 files (section 1.4)
  - `test_uc1.py` — Section 1.4. Checks the contract of the operation оформити_замовлення: pre- and postconditions.
  - `uc1.py` — Section 1.4. Implementation of the system operation оформити_замовлення (UC1) following the design model.

Other files (`.puml`, `.ocl`, `.uml`, `.json`, `.csv`, `*_output.txt`) are the case models and the saved run results the book refers to.

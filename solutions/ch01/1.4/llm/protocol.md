# Exercise 1.4-5. Protocol of the experiment "UC1 → code at once" versus "UC1 → stages → code"

## Input

- The text of use case UC1 from `chapters/ch05/code/p54/uc_specs_v3.md`, section `# UC1`. Version v3 is taken because v1
  contains deliberate level defects ("saves to the database", subsection 4.3).
- Reference tests: `chapters/ch01/code/p14/v2/test_uc1.py` (12 tests by the codes of preconditions and postconditions).
- Checking tools for intermediate artefacts: `tools/check_domain_model.py` (analysis model),
  `tools/trace_check.py` or `solutions/ch01/1.4/trace_check_glossary.py` (traceability).

## Common interface requirement (both modes)

So that the checks can run without rewriting, every code request ends with the same paragraph. It fixes only the
**system operation of the SSD** (analysis level), not design classes:

```text
The module must provide a function create_system(products, sellers), where products is a list of (id, name, price_in_kopiykas,
seller_id) and sellers is a list of (id, name, minimum_amount_in_kopiykas), and return an object with a method
place_order(customer_id, seller_id, lines) -> order, where lines is a list of (product_id, quantity).
If any precondition is violated, the method must raise an exception and leave the state unchanged.
```

## Mode A: code at once

```text
<text of UC1>
Implement this use case in Python 3.12 as a single module. <common requirement>
```

## Mode B: in stages (each step is a separate request; the answer is checked before it is passed on)

| Step | Request (abridged) | Check before the next step |
| --- | --- | --- |
| 1 | "From the text of UC1 build a domain model in PlantUML: only concepts, attributes and associations with multiplicities" | `check_domain_model.py`: 0 violations; otherwise one retry with the list of violations |
| 2 | "Build the SSD and the contract of the operation place_order" (with the model of step 1) | reviewer: every concept of the contract is in the model |
| 3 | "Assign responsibilities with the GRASP patterns: design sequence and class diagrams in PlantUML" | PlantUML without errors |
| 4 | "Implement the design model in Python; give the codes of the contract items in comments. <common requirement>" | `trace_check.py` over the artefacts of steps 1, 3, 4 |

## Metrics (for every attempt in each mode)

| Metric | How it is measured |
| --- | --- |
| Checks passed | [`checks.py`](checks.py), x/7 |
| Most frequently failed items | check codes |
| Items (A) of the checklist of 1.4.6 | model check, contract codes in the code, traceability |
| Items (R) | reviewer |
| Mixing of levels (table 1.31) | in the intermediate artefacts of mode B and in the code of mode A |
| Cost | number of requests, tokens, time |

## Criterion for the conclusion

The staged mode is considered better if its median of passed checks is higher, or is equal but the traceability of the
code to the analysis model is fuller. It is recorded separately **at which stage** of mode B each error appeared.

## Results

See [`../../1.4.md`](../../1.4.md), exercise 5.

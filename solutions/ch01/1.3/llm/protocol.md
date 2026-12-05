# Exercise 1.3-5. Protocol of the experiment "model of figure 1.13 → Java and Python code with an LLM"

## Input

- Model: [`model_1_13.puml`](model_1_13.puml), figure 1.13 without the layout parameters.
- The scenario used to compare the output is that of `chapters/ch01/code/p13` (reference output: `run_all.py`).

## Prompt (the same for both languages; `<LANGUAGE>` = Java 21 or Python 3.12)

```text
Here is a UML 2.5.1 design class model in PlantUML:
<contents of model_1_13.puml>

Implement it in <LANGUAGE> as a single file. Requirements:
1) keep the names of classes, attributes and operations from the model;
2) the stereotype <<dataType>> means an immutable type with equality by value;
3) {complete, disjoint} on Payment means a closed hierarchy; write a function describe(payment) that handles all variants
   and a function can_refund(payment) (cash cannot be refunded);
4) in main run the scenario: order No. 1024 with the lines "Borshch" 150.00 x 2 and "Pampushky" 85.00 x 1, place it,
   print the total, the amount due with a 10% discount from 300.00 and without a discount, try to add a line after
   placing, print the description and the refund possibility for the card **** 4242, cash and 500 loyalty points,
   check the equality Money(100) == Money(100).
Return only the code.
```

The names of language constructs (`sealed`, `record`, `match`) are deliberately **not** mentioned: the experiment checks
whether the model chooses the idiomatic mapping by itself (subsection 1.3.5).

## Procedure

1. 5 independent requests per language (new session, temperature 0.7, seeds 1-5); record the model name and version and the date.
2. Save every answer as `runs/<model>/<language>_<i>.java|py` without edits.
3. Compile and run Java with ECJ (`--release 21`, [`compile_java.py`](compile_java.py)) and Python with `python <file>`; compare the output with the reference.
4. Automated items (A) of the checklist of subsection 1.3.6:
   `python solutions/ch01/1.3/checklist_13.py runs/<model>/*` (items 2, 5, 6, 9);
   item 7: `mypy --strict` for Python.
5. Items (R) 1, 3, 4, 8, 10: a reviewer.
6. Exhaustiveness test: apply to every working answer the variant A edit of `installment.py`
   (add `Installment` without changing `describe`) and record whether the compiler (Java) / analyser (Python) refused.

Results of the runs: [`../../1.3.md`](../../1.3.md), exercise 5.

## Criteria for the conclusion

The difference between the languages of subsection 1.3.5 is **confirmed** if the share of answers in which the missing
`Installment` branch is detected **before execution** is substantially higher for Java than for Python without an analyser.
It is recorded separately whether the model reproduces "Java 8 habits" (`abstract class Payment` with `instanceof` or
`default` in Java, ordinary subclasses and `case _` in Python).

## Calibration of the checker

Before the run make sure that `checklist_13.py` tells correct code from incorrect code:

| File | Expected | Result |
| --- | --- | --- |
| `chapters/ch01/code/p13/OrderDemo.java` (reference) | 4/4 | 4/4 |
| `chapters/ch01/code/p13/order.py` (reference) | 4/4 | 4/4 |
| `calibration/Java8Style.java` (synthetic errors) | 0/4 | 0/4 |
| `calibration/py_style.py` (synthetic errors) | 0/4 | 0/4 |

The samples in `calibration/` were written by hand to check the tool; they are not LLM answers.

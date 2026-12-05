ROLE: You are an analyst building a domain model (analysis level, UML 2.5.1)
for a food delivery platform.
INPUT:
1. Glossary (the terms are mandatory class names; synonyms are forbidden): {glossary}
2. System requirements with identifiers (checked by req_check.py): {requirements}
3. Use case specifications (steps with events in {}): {specifications}
TASK (work in subtasks, each separately):
A. List the classes. For each, state the requirements [SR-NN] that justify it.
B. For each class list the attributes with types from the set {Integer, String, Boolean, Real,
   Money, Address, DateTime}. Mark an attribute unsupported by the requirements with the comment ' ASSUMPTION.
C. List the associations with names and multiplicities at both ends; use composition only for
   parts of a whole.
CONSTRAINTS:
- no operations, visibility, navigability or foreign keys (…Id);
- an attribute type cannot be a model class — use an association;
- do not invent classes absent from the glossary and requirements; if a concept is needed but
  missing, mark ' QUESTION.
OUTPUT FORMAT: only PlantUML code between @startuml and @enduml.
FEEDBACK (added in the following iterations):
Oracle findings on the previous version: {output of check_domain_model.py and model_grounding.py}
Fix only the listed elements and leave the rest unchanged.

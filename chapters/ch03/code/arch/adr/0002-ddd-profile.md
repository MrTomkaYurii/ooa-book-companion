# ADR-0002. Marking DDD concepts with a UML profile

Status: accepted (section 3.1)
Date: 2026-11-27
Elements: Order service, Payments service

## Context
Aggregate roots, value objects and domain events were not distinguished in the model. Informal marks are not checked.

## Decision
Use the DDDProfile profile (four stereotypes) with the OCL constraints AR1, DE1, VO1.

## Consequences
Stereotype applicability and the constraints are checked automatically. The profile is versioned separately from the models.

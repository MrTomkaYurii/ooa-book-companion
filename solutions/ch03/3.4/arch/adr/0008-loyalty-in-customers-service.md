# ADR-0008. The "Loyalty" context has no separate service yet

Status: accepted (exercise 3.4-2)
Date: 2026-11-30
Elements: Customers service

## Context
The context map has a sixth context, Loyalty. Rule C1 requires a service for each context. The context is small
(awarding points for delivered orders) and has no separate team.

## Decision
The Loyalty context is implemented as a separate module with its own data schema inside the Customers service. The
context boundary is kept in the code (a package and a ban on direct dependencies), not in the deployment. Revisit when
a separate team or an independent release cycle appears.

## Consequences
Fewer services in operation. A defect in awarding points may affect customer profiles. The exception to C1 is
allowed only for Loyalty and only while this decision is in force.

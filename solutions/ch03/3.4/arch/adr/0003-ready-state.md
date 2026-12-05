# ADR-0003. The "ready" state and deferring the courierPickedUp event

Status: proposed (section 3.3)
Date: 2026-11-27
Elements: OrderStateMachine, Delivery service

## Context
Executing the model showed that a courier can pick up an order that is not ready, while the cooking completion event is discarded.

## Decision
Introduce the "ready" state, entered on the cooking completion event; in the "preparing" state defer the courierPickedUp event.

## Consequences
The courier receives only ready orders. Changes are needed in the code of the Order service and in the pipeline checks.

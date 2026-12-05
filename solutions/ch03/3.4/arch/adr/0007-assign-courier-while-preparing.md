# ADR-0007. Assigning a courier during cooking

Status: accepted (section 4.3)
Date: 2026-11-27
Elements: OrderStateMachine, Delivery service, Order service

## Context
In version 3 of the model (section 4.2) the courier was assigned when the order moved to the "ready" state (UC3 included in UC7).
Executing the UC7 specification on the state machine (section 4.3) showed a contradiction with ADR-0003: the courierPickedUp event
is deferred in the "preparing" state, but a courier who has not yet been assigned cannot arrive before the order is ready.
The deferral lost its meaning, and the customer would wait for a courier after the dish was ready.

## Decision
Assign the courier when the merchant accepts the order (UC3 included in UC6; entry action of the "preparing" state).
Deferring the courierPickedUp event in the "preparing" state applies to an assigned courier who arrives before the order is ready.

## Consequences
The courier arrives while the order is being cooked; handover happens right after it is marked ready.
Requirements SR-08 and SR-09 (requirements_v4.json), the merchant and courier use case diagram (uc_v3_seller_courier.puml)
and the state machine (order_states_v4.puml) are changed. If cooking is canceled, the assigned courier must be released — an open question.

# ADR-0009. Cancelling an order while it is being prepared

Status: accepted (exercise 2.3-6)
Date: 2026-11-30
Elements: preparing --cancel--> cancelled, handedToCourier, courierAssigned --orderCancelled--> cancelled, models/order_states.puml, models/delivery_states.puml

## Context
A customer may want to cancel an order when the merchant has already started preparing the dish. At first the code allowed it silently (listing 2.13: the transition existed only in code), which the pipeline reported as a divergence between model and code. The question: whether to allow cancellation in the "preparing" stage, and what happens to the merchant's costs and to an already assigned courier.

## Decision
Cancellation in the "preparing" state is allowed with the effect `compensateMerchant`; the customer gets a full refund. After handover to the courier ("handedToCourier") cancellation is forbidden — only a return through support. If a courier is already assigned, Delivery receives the event `orderCancelled` and moves to "cancelled"; a courier on the way (state "onTheWay") does not receive the cancellation.

## Consequences
The merchant bears risk only within the compensation, and the customer has a predictable rule "until handover to the courier". The model gets a transition effect (`/ compensateMerchant`) that needs an operation contract (chapter 6). The Order and Delivery machines have consistent events, which the test `test_consistency_with_order` checks.

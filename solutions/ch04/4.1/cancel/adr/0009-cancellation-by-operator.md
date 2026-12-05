# ADR-0009. Cancellation during cooking is a separate operator event

Status: accepted (exercise 4.1-3)
Date: 2026-11-30
Elements: OrderStateMachine, Order service

## Context
SR-21: in the states "preparing" and "ready" only a support operator may cancel an order. Version 3 of the state
machine does not distinguish the initiator of the "cancel" event. A guard on an initiator attribute and a separate
event were considered.

## Decision
The customer event "cancel" is handled only in the states "created" and "paid". For the states "preparing" and "ready"
the event "cancelByOperator" is introduced. The right to send it is checked by the API gateway and the service (the
operator role).

## Consequences
The state × event matrix shows the rule without evaluating guards. Two commands instead of one in the service
interface. The model does not guarantee that the event was sent by an operator: this is an authorisation requirement
that has to be verified by a code test.

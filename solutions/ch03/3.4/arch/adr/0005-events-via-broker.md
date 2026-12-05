# ADR-0005. Asynchronous interaction of contexts through an event broker

Status: accepted (section 5.3)
Date: 2026-11-27
Elements: Event broker, Order service, Delivery service, PaymentEventHandler

## Context
Bounded contexts must be loosely coupled; the OrderPaid and DeliveryCompleted events are published by one context and handled by others.

## Decision
Contexts exchange domain events through a message broker; synchronous calls are used only for commands.

## Consequences
Repeated and late events must be handled (ADR-0004). The order of events between contexts is not guaranteed.

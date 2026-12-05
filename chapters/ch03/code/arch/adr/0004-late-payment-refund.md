# ADR-0004. Refunding a late payment in the Payments service

Status: accepted (section 3.3)
Date: 2026-11-27
Elements: Payments service, Event broker, Payment provider

## Context
A payment confirmation may arrive after the order has been canceled by time-out; the money is then charged but there is no order.

## Decision
The Payments service, on receiving a confirmation for a canceled order, initiates a refund through the payment provider.

## Consequences
The order state machine does not become more complex. The Payments service must know the state of the order (a query or an event).

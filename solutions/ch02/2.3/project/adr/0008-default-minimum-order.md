# ADR-0008. Default value of the attribute minOrder

Status: accepted (exercise 2.3-6)
Date: 2026-11-30
Elements: Merchant.minOrder, Merchant, models/domain_v2.puml

## Context
Requirement R5 (1.4.4) added a mandatory attribute `minOrder : Money` to the concept Merchant. The model pipeline classifies the change as MIGRATION: existing merchants have no value, while precondition R5 of the contract `place_order` compares every order total with it. Three options were considered:
1) make the attribute optional `[0..1]`: a compatible change, but a missing value has to be interpreted in R5 ("no limit" or "data error"), and the interpretation disappears from the model;
2) a single threshold for the platform (for example, UAH 200.00): a business decision the customer has not made;
3) the attribute stays mandatory; the migration sets UAH 0.00 for existing merchants.

## Decision
Option 3. In the analysis model the attribute is mandatory and the model sets no default value. The data migration sets `minOrder = UAH 0.00` for merchants created before R5; new merchants set the value explicitly at registration.

## Consequences
R5 always holds for existing merchants (behaviour does not change), so deployment is safe. The value 0.00 is the business value "no minimum", not a technical stub, so it may be shown to the merchant. The migration script and the test "an order of UAH 0.01 at a merchant without a minimum is accepted" are mandatory parts of the change.

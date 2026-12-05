# The analyst's reference for SR-L1 (written before the requests to the LLM)

**Requirement SR-L1.** A customer has a bonus account. For every delivered order the customer receives 1 point for every
full 20 UAH of the order total. During checkout the customer may redeem points (1 point = 1 UAH): not more than 30 %
of the order total and not more than the balance. If the order is cancelled, the redeemed points return to the account.
The minimum order amount is checked before points are redeemed.

| Stage | Facts that must be in the result |
| --- | --- |
| Glossary | G1 bonus point; G2 point balance; G3 redemption; G4 accrual; G5 no concepts invented beyond the requirement (levels, expiry, promotions) |
| Model | M1 point balance of the customer (Integer); M2 number of redeemed points in the order (Integer); M3 no flags and superfluous reference attributes |
| Invariants | I1 balance >= 0; I2 redeemed >= 0; I3 redeemed <= 30 % of the total; no rounding up |
| Contract | K1 parameter with the number of points; K2 pre: points >= 0; K3 pre: points <= balance; K4 pre: points <= 30 % of the total; K5 effect: record the redeemed points; K6 effect: decrease the balance; K7 R4 (minimum amount) without the points |
| Responsibilities | O1 the balance is changed by Customer (owner of the data), not by a controller; O2 the 30 % limit is checked by Order; O3 return of points on cancellation |
| Code | tests `tests.py`, written before the request |

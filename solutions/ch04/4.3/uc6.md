# UC6 Accept order
Level: user goal
Primary actor: Merchant
Stakeholders and interests: Merchant — start cooking only paid orders; Customer — know that the order is accepted; Courier — arrive before the dish is ready.
Preconditions: The order is in the "paid" state.
Minimal guarantees: If the order is not accepted, the merchant does not start cooking and no courier is assigned.
Success guarantees: The order is in the "preparing" state; the courier assignment has been initiated.
Trigger: The system informs the merchant of a new paid order.
Main scenario:
1. The merchant reviews the contents of the new order.
2. The merchant accepts the order. {merchantAccepted}
3. The system moves the order to the "preparing" state. [SR-18]
4. The system assigns a courier to the order (UC3). [SR-08]
5. The system confirms to the merchant that the order is accepted.
Extensions:
2a. Meanwhile the customer has cancelled the order: {cancel}
  1. The system informs the merchant that the order is cancelled and need not be cooked.
  2. The scenario ends in failure; the order remains in the "cancelled" state.
4a. There are no free couriers:
  1. The system continues the search for a courier by the rules of UC3 without stopping the cooking.
  2. The scenario returns to step 5.
Requirements: SR-18, SR-08

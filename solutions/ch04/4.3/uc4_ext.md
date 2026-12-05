# UC4 Confirm delivery
Level: user goal
Primary actor: Courier
Stakeholders and interests: Courier — be paid for the delivery; Customer — receive exactly their own order; Merchant — a confirmation that the order is delivered.
Preconditions: The order is in the "handedToCourier" state.
Minimal guarantees: The delivery is not counted without checking the code; the order remains in the "handedToCourier" state.
Success guarantees: The order is in the "delivered" state; the actual delivery time is recorded.
Trigger: The courier arrives at the delivery address.
Main scenario:
1. The courier informs the customer of the arrival.
2. The customer shows the courier the order code.
3. The courier passes the order code to the system (UC11).
4. The system checks the code against the order code. [SR-25]
5. The courier confirms the delivery. {confirmDelivery}
6. The system records the actual delivery time and moves the order to the "delivered" state. [SR-11]
Extensions:
1a. The courier cannot contact the customer:
  1. The courier waits at the address and tries again.
  2. The scenario returns to step 1.
2a. The customer is not at the address:
  1. The courier informs the support operator that delivery is impossible.
  2. The scenario ends in failure.
2b. The customer cannot show the code:
  1. The courier asks the support operator for another way to check the recipient.
  2. The scenario ends in failure.
2c. The customer refuses to accept the order: {customerRefused}
  1. The system records the refusal and its reason.
  2. The scenario ends in failure; the order moves to the "notDelivered" state.
3a. The courier's application has no connection to the system:
  1. The courier passes the code again after the connection is restored.
  2. The scenario returns to step 3.
4a. The code does not match:
  1. The system informs the courier that the code does not match.
  2. The scenario returns to step 2.
5a. The customer found damage and does not accept the order: {customerRefused}
  1. The courier records the damage.
  2. The scenario ends in failure; the order moves to the "notDelivered" state.
6a. The actual time cannot be recorded because of a system failure:
  1. The system keeps the confirmation event and records the time after recovery from the courier application's timestamp.
  2. The scenario returns to step 6.
Requirements: SR-11, SR-25

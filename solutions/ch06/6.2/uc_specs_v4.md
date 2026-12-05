# UC1 Place order
Level: user goal
Primary actor: Customer
Stakeholders and interests: Customer — place an order quickly and without errors in the amount; Merchant — receive orders not smaller than their minimum amount; Courier — receive an exact delivery address.
Preconditions: The customer is authenticated; the cart contains products of one merchant.
Minimal guarantees: An order with an amount less than the merchant's minimum amount is not created; products are not reserved without an order.
Success guarantees: The order is stored in the "created" state with items and historical prices; the products are reserved; the customer sees the order number.
Trigger: The customer decides to order the contents of the cart.
Main scenario:
1. The customer chooses to place an order for the products in the cart.
2. The system shows the order contents, the amount and the default delivery address. [SR-01]
3. The customer confirms the contents, the address and the checkout.
4. The system checks that the order amount is not less than the merchant's minimum amount. [SR-02]
5. The system creates the order in the "created" state and reserves the products.
6. The system shows the customer the order number and offers to pay for it (UC2).
Extensions:
3a. The customer changes the order contents or the address:
  1. The customer changes the quantity of products or the delivery address.
  2. The scenario returns to step 2.
4a. The order amount is less than the merchant's minimum amount:
  1. The system rejects the checkout. [SR-02]
  2. The system shows the customer the merchant's minimum amount. [SR-19]
  3. The scenario returns to step 1.
Requirements: SR-01, SR-02, SR-19; quality — SR-12 (no more than three customer steps: 1, 3 and payment)

# UC2 Pay for order
Level: user goal
Primary actor: Customer
Stakeholders and interests: Customer — pay safely and quickly; Merchant — start cooking only paid orders; Security service — the platform stores no card data.
Preconditions: The order is in the "created" state.
Minimal guarantees: Card data are not stored on the platform [SR-15]; an unpaid order moves to the "cancelled" state after 15 min and the product reservation is released.
Success guarantees: The order is in the "paid" state; the merchant is notified.
Trigger: The customer chooses to pay for a placed order.
Main scenario:
1. The customer chooses to pay for the order and picks a payment method.
2. The system passes the amount and order number to the payment provider without storing card data. [SR-15]
3. The payment provider confirms the payment. {paymentConfirmed}
4. The system moves the order to the "paid" state and notifies the merchant. [SR-03, SR-20]
5. The system shows the customer the payment confirmation.
Extensions:
3a. The payment provider declines the payment:
  1. The system shows the customer the reason for the refusal.
  2. The scenario returns to step 1.
*a. The payment is not confirmed within 15 min after placing: {after(15 min)}
  1. The system cancels the order and releases the product reservation. [SR-04]
  2. The scenario ends in failure.
Requirements: SR-03, SR-20, SR-15, SR-04

# UC3 Assign courier
Level: subfunction
Primary actor: Merchant (through UC6)
Stakeholders and interests: Courier — receive orders near their location; Customer — get the food while it is hot; Merchant — not keep a ready order.
Preconditions: The order is in the "preparing" state.
Minimal guarantees: The order has no more than one assigned courier.
Success guarantees: A free courier nearest to the merchant is assigned to the order; the courier has confirmed the assignment; the order is in the "preparing" state.
Trigger: The merchant accepts the order (UC6).
Main scenario:
1. The system requests from the map service the distances from the merchant to free couriers. [SR-08]
2. The map service returns the distances.
3. The system offers the order to the nearest free courier.
4. The courier accepts the assignment.
5. The system attaches the courier to the delivery of the order.
Extensions:
2a. There are no free couriers:
  1. The system repeats the search in 2 min.
  2. The scenario returns to step 1.
4a. The courier declines the assignment:
  1. The system excludes the courier from the list for this order.
  2. The scenario returns to step 3.
Requirements: SR-08

# UC4 Confirm delivery
Level: user goal
Primary actor: Courier
Stakeholders and interests: Courier — be paid for the delivery; Customer — receive exactly their own order; Merchant — a confirmation that the order is delivered.
Preconditions: The order is in the "handedToCourier" state.
Minimal guarantees: The delivery is not counted without checking the code; the order remains in the "handedToCourier" state.
Success guarantees: The order is in the "delivered" state; the actual delivery time is recorded.
Trigger: The courier arrives at the delivery address.
Main scenario:
1. The courier informs the customer about the arrival.
2. The customer shows the courier the order code.
3. The courier passes the order code to the system (UC11).
4. The system compares the code with the order code. [SR-25]
5. The courier confirms the delivery. {confirmDelivery}
6. The system records the actual delivery time and moves the order to the "delivered" state. [SR-11]
Extensions:
4a. The code does not match:
  1. The system informs the courier that the code does not match.
  2. The scenario returns to step 2.
2a. The customer is not at the address:
  1. The courier informs the support operator that delivery is impossible.
  2. The scenario ends in failure.
5a. The customer has chosen to pay in cash:
  1. The courier receives cash from the customer for the order total.
  2. The courier confirms the delivery. {confirmDelivery}
  3. The system records a cash payment for the order total and the actual delivery time and moves the order to the "delivered" state. [SR-27]
  4. The scenario ends in success.
Requirements: SR-11, SR-25, SR-27

# UC5 Cancel order
Level: user goal
Primary actor: Customer
Stakeholders and interests: Customer — not lose money; Merchant — compensation if cooking has already started; Support operator — handle cancellations that need a decision.
Preconditions: The order is in the "paid" state.
Minimal guarantees: If the cancellation is rejected, the order state does not change.
Success guarantees: The order is in the "cancelled" state; the money is returned to the customer (UC13); the product reservation is released.
Trigger: The customer decides to give up the order.
Main scenario:
1. The customer chooses to cancel the order.
2. The system checks that the order is in a state in which the customer may cancel it. [SR-05]
3. The customer confirms the cancellation. {cancel}
4. The system moves the order to the "cancelled" state and releases the product reservation.
5. The system returns the money to the customer (UC13, extension point "after cancellation"). [SR-06]
Extensions:
2a. Meanwhile the merchant has accepted the order: {merchantAccepted}
  1. The system informs the customer that the order is already being cooked and can be cancelled only through the support operator. [SR-21]
  2. The scenario ends in failure; the order remains in the "preparing" state.
2b. The order is already being cooked, and the customer turns to the support operator: {merchantAccepted}
  1. The support operator considers the request and cancels the order. {cancel} [SR-21]
  2. The system accrues the merchant compensation (UC12), releases the assigned courier and moves the order to the "cancelled" state. [SR-07, SR-28]
  3. The scenario ends in success for the support operator; the order is in the "cancelled" state.
Requirements: SR-05, SR-06, SR-07, SR-21, SR-28

# UC7 Mark order ready
Level: user goal
Primary actor: Merchant
Stakeholders and interests: Merchant — hand over the order quickly; Courier — not wait for an order that is not ready; Customer — get the food hot.
Preconditions: The order is in the "preparing" state; a courier is assigned (UC3 as part of UC6).
Minimal guarantees: The courier does not receive an order that is not ready [SR-09].
Success guarantees: The order is in the "ready" state; the assigned courier sees that the order can be picked up.
Trigger: The merchant finishes cooking and packing.
Main scenario:
1. The merchant packs the order and attaches the order code.
2. The merchant marks the order ready. {merchantMarkedReady}
3. The system moves the order to the "ready" state. [SR-24]
4. The system informs the assigned courier that the order can be picked up.
Extensions:
1a. The assigned courier arrived and confirmed the receipt before the order was ready: {courierPickedUp}
  1. The system defers the courier's confirmation until the transition to the "ready" state. [SR-09]
  2. The scenario returns to step 1; after step 3 the order moves at once to the "handedToCourier" state.
Requirements: SR-24, SR-09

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

# UC8 Pick up order
Level: user goal
Primary actor: Courier
Stakeholders and interests: Courier — not wait for an order that is not ready and pick up their own one; Merchant — hand the order only to the assigned courier; Customer — get the food hot.
Preconditions: The order is in the "ready" state; a courier is assigned.
Minimal guarantees: The order is not handed over without checking the code [SR-25].
Success guarantees: The order is in the "handedToCourier" state; the customer is notified.
Trigger: The assigned courier arrives at the venue.
Main scenario:
1. The courier receives from the merchant the packed order with the code.
2. The courier passes the order code to the system (UC11).
3. The system checks the code against the order code. [SR-25]
4. The system moves the order to the "handedToCourier" state {courierPickedUp}
5. The system informs the customer that the order is handed to the courier. [SR-22]
Extensions:
1a. The courier arrived before the order was ready:
  1. The system defers the courier's confirmation until the transition to the "ready" state. [SR-09]
  2. The scenario returns to step 2.
3a. The code does not match:
  1. The system informs the courier that the code does not match.
  2. The scenario returns to step 2.
*a. The order is cancelled by the operator before the courier picked it up:
  1. The system informs the courier that the order is cancelled.
  2. The scenario ends in failure.
Requirements: SR-25, SR-22, SR-09

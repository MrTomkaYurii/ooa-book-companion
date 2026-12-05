# UC1 Place order
Level: user goal
Primary actor: Customer
Stakeholders and interests: Customer — get food quickly; Merchant — receive orders not smaller than the minimum amount.
Preconditions: The customer is authenticated; the cart contains products of one merchant.
Success guarantees: The order is stored in the "created" state.
Main scenario:
1. The customer opens the cart.
2. The customer clicks the "Place" button.
3. The system shows the order contents and the amount. [SR-01]
4. The customer types the delivery address.
5. The system checks the address.
6. The customer confirms the checkout.
7. The system checks the minimum amount. [SR-02]
8. If the amount is less than the minimum, the system shows an error.
9. The system saves the order to the database.
10. The system reserves the products.
11. The system shows the order number.
Extensions:
5a. The address is outside the delivery area:
  1. The system informs the customer.
Requirements: SR-01, SR-02

# UC2 Pay for order
Level: user goal
Primary actor: Customer
Stakeholders and interests: Customer — pay safely; Merchant — start cooking only a paid order.
Preconditions: The order is in the "created" state.
Minimal guarantees: Card data are not stored on the platform.
Success guarantees: The order is in the "paid" state.
Trigger: The customer chooses payment after checkout.
Main scenario:
1. The customer chooses a payment method.
2. The system passes the order amount to the payment provider. [SR-15]
3. The payment provider confirms the payment. {paymentApproved}
4. The system moves the order to the "paid" state. [SR-03]
Extensions:
6a. The payment is declined:
  1. The system informs the customer about the refusal.
  2. The scenario returns to step 1.
Requirements: SR-03, SR-15

# UC3 Assign courier
Level: subfunction
Primary actor: System
Stakeholders and interests: Courier — receive orders nearby; Customer — fast delivery.
Preconditions: The order is in the "ready" state.
Minimal guarantees: The order is not left without a courier.
Success guarantees: A courier is assigned to the order; the order is in the "ready" state.
Trigger: The order becomes ready.
Main scenario:
1. The system requests the distances to free couriers from the map service. [SR-08]
2. The system assigns the nearest courier.
3. The courier confirms the assignment.
Extensions:
3a. The courier declines the assignment:
  1. The system chooses the next courier.
  2. The scenario returns to step 2.
Requirements: SR-08

# UC4 Confirm delivery
Level: user goal
Primary actor: Courier
Stakeholders and interests: Courier — be paid for the delivery; Customer — receive exactly their own order.
Preconditions: The order is in the "handedToCourier" state.
Minimal guarantees: The delivery is not counted without checking the code.
Success guarantees: The order is in the "delivered" state; the actual delivery time is recorded.
Trigger: The courier arrives at the delivery address.
Main scenario:
1. The courier informs the customer about the arrival.
2. The customer shows the courier the order code.
3. The system compares the code with the order code. [SR-25]
4. The system records the actual delivery time. [SR-11]
Extensions:
3a. The code does not match:
  1. The system informs the courier.
Requirements: SR-11, SR-25

# UC5 Cancel order
Level: user goal
Primary actor: Customer
Stakeholders and interests: Customer — not lose money; Merchant — receive compensation for the products used.
Preconditions: The order is in the "preparing" state.
Minimal guarantees: The order state does not change if the cancellation is rejected.
Success guarantees: The order is in the "cancelled" state.
Trigger: The customer decides to give up the order.
Main scenario:
1. The customer chooses to cancel the order.
2. The customer confirms the cancellation. {cancel}
3. The system moves the order to the "cancelled" state. [SR-05]
4. If the order is paid, the system returns the money to the customer. [SR-06]
Extensions:
Requirements: SR-05, SR-06

# UC7 Mark order ready
Level: user goal
Primary actor: Merchant
Stakeholders and interests: Merchant — hand over the order quickly; Courier — not wait for an order that is not ready.
Preconditions: The order is in the "preparing" state.
Minimal guarantees: The courier does not receive an order that is not ready.
Success guarantees: The order is in the "ready" state; a courier is assigned (UC3).
Trigger: The merchant finishes cooking.
Main scenario:
1. The merchant packs the order.
2. The merchant marks the order ready. {merchantMarkedReady}
3. The system moves the order to the "ready" state. [SR-24]
4. The system assigns a courier (UC3). [SR-08]
Extensions:
1a. The courier arrived earlier and confirmed the receipt of an order that is not ready: {courierPickedUp}
  1. The system defers the courier's confirmation until the "ready" state. [SR-09]
  2. The scenario returns to step 1.
Requirements: SR-24, SR-08, SR-09

# Decisions on the discarded "state × event" pairs of machine v6

| State | Event | Decision | Explanation |
| --- | --- | --- | --- |
| created | acceptAssignment | ANSWER | refusal to the courier: impossible in state "created" |
| created | confirmDelivery | ANSWER | refusal to the courier: impossible in state "created" |
| created | courierPickedUp | ANSWER | refusal to the courier: impossible in state "created" |
| created | merchantMarkedReady | ANSWER | refusal to the merchant: impossible in state "created" |
| created | rejectAssignment | ANSWER | refusal to the courier: impossible in state "created" |
| paid | acceptAssignment | ANSWER | refusal to the courier: impossible in state "paid" |
| paid | confirmDelivery | ANSWER | refusal to the courier: impossible in state "paid" |
| paid | courierPickedUp | ANSWER | refusal to the courier: impossible in state "paid" |
| paid | merchantMarkedReady | ANSWER | refusal to the merchant: impossible in state "paid" |
| paid | paymentConfirmed | IDEMPOTENT | the provider repeated the confirmation |
| paid | rejectAssignment | ANSWER | refusal to the courier: impossible in state "paid" |
| cancelled | acceptAssignment | ANSWER | refusal to the courier: the order is closed |
| cancelled | cancel | IDEMPOTENT | already done — confirm to the customer or operator without repeating the effects |
| cancelled | confirmDelivery | ANSWER | refusal to the courier: the order is closed |
| cancelled | courierPickedUp | ANSWER | refusal to the courier: the order is closed |
| cancelled | merchantAccepted | ANSWER | refusal to the merchant: the order is closed |
| cancelled | merchantMarkedReady | ANSWER | refusal to the merchant: the order is closed |
| cancelled | paymentConfirmed | OTHER CONTEXT | late payment: Payments refunds the money (ADR-0004) |
| cancelled | rejectAssignment | ANSWER | refusal to the courier: the order is closed |
| preparing | acceptAssignment | REGION | handled by the other region |
| preparing | confirmDelivery | ANSWER | refusal to the courier: impossible in state "preparing" |
| preparing | merchantAccepted | IDEMPOTENT | already done — confirm to the merchant without repeating the effects |
| preparing | paymentConfirmed | IDEMPOTENT | the provider repeated the confirmation |
| preparing | rejectAssignment | REGION | handled by the other region |
| ready | acceptAssignment | REGION | handled by the other region |
| ready | confirmDelivery | ANSWER | refusal to the courier: impossible in state "ready" |
| ready | merchantAccepted | IDEMPOTENT | already done — confirm to the merchant without repeating the effects |
| ready | merchantMarkedReady | IDEMPOTENT | already done — confirm to the merchant without repeating the effects |
| ready | paymentConfirmed | IDEMPOTENT | the provider repeated the confirmation |
| ready | rejectAssignment | REGION | handled by the other region |
| courierSearch | confirmDelivery | ANSWER | refusal to the courier: impossible in state "courierSearch" |
| courierSearch | merchantAccepted | IDEMPOTENT | already done — confirm to the merchant without repeating the effects |
| courierSearch | merchantMarkedReady | REGION | handled by the other region |
| courierSearch | paymentConfirmed | LOG | no payment is expected in this state — check in Payments |
| courierAssigned | acceptAssignment | IDEMPOTENT | already done — confirm to the courier without repeating the effects |
| courierAssigned | confirmDelivery | ANSWER | refusal to the courier: impossible in state "courierAssigned" |
| courierAssigned | merchantAccepted | IDEMPOTENT | already done — confirm to the merchant without repeating the effects |
| courierAssigned | merchantMarkedReady | REGION | handled by the other region |
| courierAssigned | paymentConfirmed | LOG | no payment is expected in this state — check in Payments |
| courierAssigned | rejectAssignment | ANSWER | refusal to the courier: impossible in state "courierAssigned" |
| handedToCourier | acceptAssignment | ANSWER | refusal to the courier: impossible in state "handedToCourier" |
| handedToCourier | cancel | ANSWER | refusal to the customer or operator: the order is already on its way; suggest contacting support |
| handedToCourier | courierPickedUp | IDEMPOTENT | already done — confirm to the courier without repeating the effects |
| handedToCourier | merchantAccepted | IDEMPOTENT | already done — confirm to the merchant without repeating the effects |
| handedToCourier | merchantMarkedReady | IDEMPOTENT | already done — confirm to the merchant without repeating the effects |
| handedToCourier | paymentConfirmed | IDEMPOTENT | the provider repeated the confirmation |
| handedToCourier | rejectAssignment | ANSWER | refusal to the courier: impossible in state "handedToCourier" |
| delivered | acceptAssignment | ANSWER | refusal to the courier: the order is closed |
| delivered | cancel | ANSWER | refusal to the customer or operator: the order is closed |
| delivered | confirmDelivery | IDEMPOTENT | already done — confirm to the courier without repeating the effects |
| delivered | courierPickedUp | IDEMPOTENT | already done — confirm to the courier without repeating the effects |
| delivered | merchantAccepted | IDEMPOTENT | already done — confirm to the merchant without repeating the effects |
| delivered | merchantMarkedReady | IDEMPOTENT | already done — confirm to the merchant without repeating the effects |
| delivered | paymentConfirmed | IDEMPOTENT | the provider repeated the confirmation |
| delivered | rejectAssignment | ANSWER | refusal to the courier: the order is closed |

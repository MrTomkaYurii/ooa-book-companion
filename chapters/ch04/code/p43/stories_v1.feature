# language: en
# Draft backlog of the first iteration (before checking), section 4.3.

Feature: US-01 Checkout and payment
  As a user, I want to quickly place and pay for an order.
  Use case: UC1, UC2; requirements: SR-01, SR-03

  Scenario: successful checkout
    Given a new order
    When the event "place" occurs
    Then the order is in the "created" state

Feature: US-03 Pay by card
  As a customer, I want to pay for an order by card, so that the merchant starts cooking it.
  Use case: UC2; requirements: SR-03

  Scenario: the payment is confirmed
    Given an order in the "created" state
    When the event "paymentConfirmed" occurs
    Then the order is in the "paid" state
    And the action "notifyMerchant" has been performed

Feature: US-04 Payment time-out
  As a merchant, I want unpaid orders to be cancelled, so that products do not stay reserved.
  Use case: UC2; requirements: SR-30

  Scenario: the order is not paid in time
    Given an order in the "created" state
    When the event "after(15 min)" occurs
    Then the order is in the "cancelled" state

Feature: US-05 Order cancellation
  As a customer, I want to cancel an order, so that I get my money back.
  Use case: UC5; requirements: SR-05, SR-06

  Scenario: cancellation during cooking
    Given an order in the "preparing" state
    When the event "cancel" occurs
    Then the order is in the "cancelled" state
    And the action "refundMoney" has been performed

Feature: US-06 Cancellation by the operator
  As a support operator, I want to cancel an order that is already being cooked, so that I resolve a complaint.
  Use case: UC5; requirements: SR-21

  Scenario: the operator cancels the order
    Given an order in the "preparing" state
    When the event "cancel" occurs
    Then the order is in the "canceled" state

Feature: US-07 Courier assignment
  As a system, I want to assign a courier, so that the order is delivered.
  Use case: UC3; requirements: SR-08

  Scenario: the courier is assigned
    Given an order in the "preparing" state
    When the event "merchantMarkedReady" occurs
    Then the order is in the "ready" state
    And the action "assignCourier" has been performed

Feature: US-08 Pick-up of the order by the courier
  As a courier, I want to pick up an order as soon as I arrive at the merchant, so that I do not wait.
  Use case: UC8; requirements: SR-22

  Scenario: the courier arrived early
    Given an order in the "preparing" state
    When the event "courierPickedUp" occurs
    Then the order is in the "handedToCourier" state

Feature: US-09 Delivery confirmation
  As a courier, I want to confirm a delivery, so that it is counted.
  Use case: UC4; requirements: SR-11

Feature: US-11 Pay by card (repeat)
  As a customer, I want to pay for an order by card, so that the merchant starts cooking it.
  Use case: UC2; requirements: SR-03

  Scenario: the payment is confirmed
    Given an order in the "created" state
    When the event "paymentConfirmed" occurs
    Then the order is in the "paid" state

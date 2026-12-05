# language: en
# Backlog of the first iteration: stories as use case slices (Use-Case 2.0) with acceptance criteria, section 4.3.

Feature: US-01 Placing an order
  As a customer, I want to place an order for products of one merchant, so that I get food from the chosen place.
  Use case: UC1 (main scenario); requirements: SR-01

  Scenario: the order is created and the products are reserved
    Given a new order
    When the event "place" occurs
    Then the order is in the "created" state
    And the action "reserveProducts" has been performed

Feature: US-02 Merchant's minimum amount
  As a customer, I want to see the merchant's minimum amount when my order is below it, so that I know how much to add.
  Use case: UC1 (extension 4a); requirements: SR-02, SR-19

  Scenario: checkout is rejected because of the minimum amount
    Given a cart of UAH 150.00 at a merchant with a minimum amount of UAH 200.00
    When the customer places the order
    Then the checkout is rejected and the minimum amount of UAH 200.00 is shown

Feature: US-03 Payment of an order
  As a customer, I want to pay for an order by card, so that the merchant starts cooking it.
  Use case: UC2 (main scenario); requirements: SR-03, SR-15

  Scenario: the payment is confirmed
    Given an order in the "created" state
    When the event "paymentConfirmed" occurs
    Then the order is in the "paid" state
    And the action "notifyMerchant" has been performed

Feature: US-04 Payment time-out
  As a merchant, I want an unpaid order to be cancelled after 15 min, so that products do not stay reserved.
  Use case: UC2 (extension *a); requirements: SR-04

  Scenario: the order is not paid in time
    Given an order in the "created" state
    When the event "after(15 min)" occurs
    Then the order is in the "cancelled" state
    And the action "releaseReservation" has been performed

Feature: US-05 Cancellation of a paid order
  As a customer, I want to cancel a paid order before cooking starts, so that I get my money back.
  Use case: UC5 (main scenario), UC13; requirements: SR-05, SR-06

  Scenario: the money is returned
    Given an order in the "paid" state
    When the event "cancel" occurs
    Then the order is in the "cancelled" state
    And the action "refundMoney" has been performed

Feature: US-06 Cancellation by an operator
  As a support operator, I want to cancel an order that is already being cooked, so that I resolve the customer's complaint.
  Use case: UC5, UC12; requirements: SR-21, SR-07, SR-28

  Scenario: the merchant receives compensation
    Given an order in the "preparing" state
    When the event "cancel" occurs
    Then the order is in the "cancelled" state
    And the action "compensateMerchant" has been performed
    And the action "releaseCourier" has been performed

  Scenario: the courier is also released when a ready order is cancelled
    Given an order in the "ready" state
    When the event "cancel" occurs
    Then the order is in the "cancelled" state
    And the action "releaseCourier" has been performed

Feature: US-07 Assigning a courier during cooking
  As a merchant, I want a courier to be assigned as soon as I accept an order, so that the courier arrives by the time the dish is ready.
  Use case: UC6, UC3; requirements: SR-18, SR-08

  Scenario: the courier is assigned on acceptance
    Given an order in the "paid" state
    When the event "merchantAccepted" occurs
    Then the order is in the "preparing" state
    And the action "assignCourier" has been performed

Feature: US-08 Handing the order to a waiting courier
  As a courier, I want to receive the order as soon as the merchant marks it ready, so that I do not have to confirm the receipt a second time.
  Use case: UC7 (extension 1a), UC8; requirements: SR-24, SR-09, SR-22

  Scenario: the deferred confirmation takes effect after the order is ready
    Given an order in the "preparing" state
    When the events "courierPickedUp" and "merchantMarkedReady" occur
    Then the order is in the "handedToCourier" state
    And the action "notifyCustomer" has been performed

Feature: US-09 Delivery confirmation
  As a courier, I want to confirm a delivery with the customer's code, so that the delivery is credited to me.
  Use case: UC4, UC11; requirements: SR-11, SR-25

  Scenario: the delivery is confirmed
    Given an order in the "handedToCourier" state
    When the event "confirmDelivery" occurs
    Then the order is in the "delivered" state

Feature: US-10 Tracking an order
  As a customer, I want to see the current status of an order, so that I know when to expect the courier.
  Use case: UC9; requirements: SR-10

  Scenario: the status is shown
    Given a customer's order handed to a courier
    When the customer opens the order
    Then the system shows the status and the courier's name

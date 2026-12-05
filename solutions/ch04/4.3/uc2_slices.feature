# language: en
# Exercise 4.3-4. Slices of the use case UC2 "Pay for order" (Use-Case 2.0).

Feature: US-21 Slice 1 — successful payment
  As a customer, I want to pay for a placed order, so that the merchant starts cooking it.
  Use case: UC2 (main scenario); requirements: SR-03

  Scenario: the payment is confirmed
    Given an order in the "created" state
    When the event "paymentConfirmed" occurs
    Then the order is in the "paid" state
    And the action "notifyMerchant" has been performed

Feature: US-22 Slice 2 — card data do not reach the platform
  As a customer, I want to enter card data only at the provider, so that the platform does not store them.
  Use case: UC2 (step 2); requirements: SR-15

  Scenario: the platform's request contains no card data
    Given an order of UAH 389.00
    When the system creates a payment at the provider
    Then the request contains only the order number, the amount and a token

Feature: US-23 Slice 3 — provider's refusal and a repeated attempt
  As a customer, I want to repeat the payment after the provider's refusal, so that I do not have to place the order again.
  Use case: UC2 (extension 3a); requirements: SR-03

  Scenario: the repeated attempt succeeds
    Given an order in the "created" state
    When the event "paymentConfirmed" occurs
    Then the order is in the "paid" state

  Scenario: the reason for the refusal is shown
    Given a provider's refusal with the reason insufficient funds
    When the customer returns to payment
    Then the reason for the refusal and the available payment methods are shown

Feature: US-24 Slice 4 — payment time-out
  As a merchant, I want an unpaid order to be cancelled after 15 min, so that products do not stay reserved.
  Use case: UC2 (extension *a); requirements: SR-04

  Scenario: the order is not paid in time
    Given an order in the "created" state
    When the event "after(15 min)" occurs
    Then the order is in the "cancelled" state
    And the action "releaseReservation" has been performed

  Scenario: a late confirmation does not restore the order
    Given an order in the "created" state
    When the events "after(15 min)" and "paymentConfirmed" occur
    Then the order is in the "cancelled" state

Feature: US-25 Slice 5 — speed of the transition to "paid"
  As a customer, I want to see the payment confirmation within a few seconds, so that I do not pay twice.
  Use case: UC2 (step 4); requirements: SR-20

  Scenario: transition time
    Given 1000 payment confirmations from the provider
    When the system processes them
    Then at least 95 % of the orders move to the paid state within 2 s

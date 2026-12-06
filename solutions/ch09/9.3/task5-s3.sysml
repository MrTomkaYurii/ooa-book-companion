package delivery {
  class Customer {
    name : String
    phone : String
  }

  class Order {
    code : OrderCode
    number : String
    createdAt : DateTime
    paymentMethod : PaymentMethod
    status : OrderStatus
    /total : Money
  }

  class OrderItem {
    qty : Integer
    price : Money
  }

  class Product {
    name : String
    price : Money
  }

  class Merchant {
    name : String
    address : Address
    minOrder : Money
  }

  class Payment {
    kind : PaymentKind
    amount : Money
    time : DateTime
  }

  class Delivery {
    address : Address
    plannedTime : DateTime
    actualTime : DateTime [0..1]
  }

  class Courier {
    name : String
    transport : VehicleType
  }

  enum OrderStatus {
    created
    paid
    preparing
    ready
    handedToCourier
    delivered
    cancelled
  }

  enum PaymentKind {
    payment
    refund
  }

  enum VehicleType {
    foot
    bicycle
    car
  }

  enum PaymentMethod {
    card
    cash
    wallet
  }

  class Address {
    city : String
    street : String
    building : String
  }

  class Money {
    total : Real
    currency : String
  }

  class DateTime {
    value : String
  }

  class OrderCode {
    value : String
  }

  // Relationships
  Customer "1" --> "0..*" Order : places
  Order "0..*" --> "1" Merchant : placed at
  Order "1" *--> "1..*" OrderItem : contains
  OrderItem "0..*" --> "1" Product : applies
  Merchant "1" *--> "0..*" Product : offers
  Order "1" --> "0..*" Payment : paid by
  Order "1" --> "1" Delivery : delivered by
  Delivery "0..*" --> "0..1" Courier : performed by

  // Constraints

  context Order
    def totalValue : Real = self.items->collect(i | i.price.total * i.qty)->sum()

    inv I1_notEmpty: self.items->notEmpty()
    inv I2_positiveQty: self.items->forAll(i | i.qty > 0)
    inv I3_nonNegativePrices: self.items->forAll(i | i.price.total >= 0)
    inv B6_minOrder: self.totalValue >= self.merchant.minOrder.total
    inv B7_oneCurrency: 
      self.items->forAll(i | i.price.currency = self.merchant.minOrder.currency) 
      and self.payments->forAll(p | p.amount.currency = self.merchant.minOrder.currency)

  context Order::status : OrderStatus
    init: OrderStatus::created

  context Delivery
    inv D1a_actualAfterPlaced: 
      self.actualTime <> null implies self.actualTime.value > self.order.createdAt.value

  context OrderCode
    inv K1_fourDigits: 
      self.value.size() = 4 and self.value.characters()->forAll(c | '0123456789'.indexOf(c) > 0)

  context Order
    inv G1_cashNoPaymentBeforeHandover: 
      (self.paymentMethod = PaymentMethod::cash and self.status <> OrderStatus::delivered) implies self.payments->isEmpty()
    inv P1_refundNotAbovePayment: 
      self.payments->select(p | p.kind = PaymentKind::refund)->collect(p | p.amount.total)->sum() <= 
      self.payments->select(p | p.kind = PaymentKind::payment)->collect(p | p.amount.total)->sum()
    inv P2_cancelledWithoutCharge: 
      self.status = OrderStatus::cancelled implies 
        self.payments->select(p | p.kind = PaymentKind::refund)->collect(p | p.amount.total)->sum() = 
        self.payments->select(p | p.kind = PaymentKind::payment)->collect(p | p.amount.total)->sum()
    inv G1_courierAfterReady: 
      (self.status = OrderStatus::ready or self.status = OrderStatus::handedToCourier or self.status = OrderStatus::delivered) implies self.delivery.courier <> null
    inv G2_deliveredHasTime: 
      self.status = OrderStatus::delivered implies self.delivery.actualTime <> null
    inv G3_timeOnlyWhenDelivered: 
      self.delivery.actualTime <> null implies self.status = OrderStatus::delivered
    inv G4_cancelledWithoutCourier: 
      self.status = OrderStatus::cancelled implies self.delivery.courier = null
    inv G5_onlinePaidInFull: 
      (self.paymentMethod <> PaymentMethod::cash and self.status <> OrderStatus::created and self.status <> OrderStatus::cancelled) implies 
        self.payments->select(p | p.kind = PaymentKind::payment)->collect(p | p.amount.total)->sum() = self.totalValue
    inv G6_cashAfterHandover: 
      (self.paymentMethod = PaymentMethod::cash and self.status = OrderStatus::delivered) implies 
        self.payments->select(p | p.kind = PaymentKind::payment)->collect(p | p.amount.total)->sum() = self.totalValue
    inv G7_courierNotBeforePreparing: 
      self.delivery.courier <> null implies 
        (self.status = OrderStatus::preparing or self.status = OrderStatus::ready or self.status = OrderStatus::handedToCourier or self.status = OrderStatus::delivered)
    inv G8_createdWithoutPayments: 
      self.status = OrderStatus::created implies self.payments->isEmpty()
    inv G9_paidOnlyOnline: 
      self.status = OrderStatus::paid implies self.paymentMethod <> PaymentMethod::cash
    inv P3_refundOnlyWhenCancelled: 
      self.payments->exists(p | p.kind = PaymentKind::refund) implies self.status = OrderStatus::cancelled
    inv U1_uniqueNumber: Order.allInstances()->isUnique(o | o.number)
    inv U2_uniqueCode: Order.allInstances()->isUnique(o | o.code.value)

  context Delivery
    inv T1_plannedAfterPlacing: self.plannedTime.value > self.order.createdAt.value

  context Payment
    inv T2_paymentNotBeforePlacing: self.time.value >= self.order.createdAt.value

  context Courier
    inv Cr1_atMostOneActive: self.deliveries->select(d | d.actualTime = null)->size() <= 1
}

package delivery {
  block Customer {
    feature name : String;
    feature phone : String;
  }

  block Order {
    feature code : OrderCode;
    feature number : String;
    feature createdAt : DateTime;
    feature paymentMethod : PaymentMethod;
    feature status : OrderStatus;
    feature /total : Money;

    def totalValue : Real = self.items->collect(i | i.price.total * i.qty)->sum();

    constraint I1_notEmpty: self.items->notEmpty();
    constraint I2_positiveQty: self.items->forAll(i | i.qty > 0);
    constraint I3_nonNegativePrices: self.items->forAll(i | i.price.total >= 0);
    constraint B6_minOrder: self.totalValue >= self.merchant.minOrder.total;
    constraint B7_oneCurrency: 
      self.items->forAll(i | i.price.currency = self.merchant.minOrder.currency) 
      and self.payments->forAll(p | p.amount.currency = self.merchant.minOrder.currency);

    constraint G1_cashNoPaymentBeforeHandover: 
      (self.paymentMethod = PaymentMethod::cash and self.status <> OrderStatus::delivered) 
      implies self.payments->isEmpty();

    constraint P1_refundNotAbovePayment: 
      self.payments->select(p | p.kind = PaymentKind::refund)->collect(p | p.amount.total)->sum() 
      <= self.payments->select(p | p.kind = PaymentKind::payment)->collect(p | p.amount.total)->sum();

    constraint P2_cancelledWithoutCharge: 
      self.status = OrderStatus::cancelled 
      implies self.payments->select(p | p.kind = PaymentKind::refund)->collect(p | p.amount.total)->sum() 
      = self.payments->select(p | p.kind = PaymentKind::payment)->collect(p | p.amount.total)->sum();

    constraint G1_courierAfterReady: 
      (self.status = OrderStatus::ready or self.status = OrderStatus::handedToCourier or self.status = OrderStatus::delivered) 
      implies self.delivery.courier <> null;

    constraint G2_deliveredHasTime: 
      self.status = OrderStatus::delivered implies self.delivery.actualTime <> null;

    constraint G3_timeOnlyWhenDelivered: 
      self.delivery.actualTime <> null implies self.status = OrderStatus::delivered;

    constraint G4_cancelledWithoutCourier: 
      self.status = OrderStatus::cancelled implies self.delivery.courier = null;

    constraint G5_onlinePaidInFull: 
      (self.paymentMethod <> PaymentMethod::cash and self.status <> OrderStatus::created and self.status <> OrderStatus::cancelled) 
      implies self.payments->select(p | p.kind = PaymentKind::payment)->collect(p | p.amount.total)->sum() = self.totalValue;

    constraint G6_cashAfterHandover: 
      (self.paymentMethod = PaymentMethod::cash and self.status = OrderStatus::delivered) 
      implies self.payments->select(p | p.kind = PaymentKind::payment)->collect(p | p.amount.total)->sum() = self.totalValue;

    constraint G7_courierNotBeforePreparing: 
      self.delivery.courier <> null 
      implies (self.status = OrderStatus::preparing or self.status = OrderStatus::ready or self.status = OrderStatus::handedToCourier or self.status = OrderStatus::delivered);

    constraint G8_createdWithoutPayments: 
      self.status = OrderStatus::created implies self.payments->isEmpty();

    constraint G9_paidOnlyOnline: 
      self.status = OrderStatus::paid implies self.paymentMethod <> PaymentMethod::cash;

    constraint P3_refundOnlyWhenCancelled: 
      self.payments->exists(p | p.kind = PaymentKind::refund) implies self.status = OrderStatus::cancelled;

    constraint U1_uniqueNumber: Order.allInstances()->isUnique(o | o.number);
    constraint U2_uniqueCode: Order.allInstances()->isUnique(o | o.code.value);
  }

  block OrderItem {
    feature qty : Integer;
    feature price : Money;
  }

  block Product {
    feature name : String;
    feature price : Money;
  }

  block Merchant {
    feature name : String;
    feature address : Address;
    feature minOrder : Money;
  }

  block Payment {
    feature kind : PaymentKind;
    feature amount : Money;
    feature time : DateTime;
  }

  block Delivery {
    feature address : Address;
    feature plannedTime : DateTime;
    feature actualTime : DateTime [0..1];

    constraint D1a_actualAfterPlaced: 
      self.actualTime <> null implies self.actualTime.value > self.order.createdAt.value;

    constraint T1_plannedAfterPlacing: 
      self.plannedTime.value > self.order.createdAt.value;
  }

  block Courier {
    feature name : String;
    feature transport : VehicleType;

    constraint Cr1_atMostOneActive: 
      self.deliveries->select(d | d.actualTime = null)->size() <= 1;
  }

  block Address <<dataType>> {
    feature city : String;
    feature street : String;
    feature building : String;
  }

  block Money <<dataType>> {
    feature total : Real;
    feature currency : String;
  }

  block DateTime <<dataType>> {
    feature value : String;
  }

  block OrderCode <<dataType>> {
    feature value : String;

    constraint K1_fourDigits: 
      self.value.size() = 4 and self.value.characters()->forAll(c | '0123456789'.indexOf(c) > 0);
  }

  enum OrderStatus {
    created;
    paid;
    preparing;
    ready;
    handedToCourier;
    delivered;
    cancelled;
  }

  enum PaymentKind {
    payment;
    refund;
  }

  enum VehicleType {
    foot;
    bicycle;
    car;
  }

  enum PaymentMethod {
    card;
    cash;
    wallet;
  }

  relationship Customer "1" -- "0..*" Order : places;
  relationship Order "0..*" -- "1" Merchant : placed at;
  relationship Order "1" *-- "1..*" OrderItem : contains;
  relationship OrderItem "0..*" -- "1" Product : applies;
  relationship Merchant "1" *-- "0..*" Product : offers;
  relationship Order "1" -- "0..*" Payment : paid by;
  relationship Order "1" -- "1" Delivery : delivered by;
  relationship Delivery "0..*" -- "0..1" Courier : performed by;
}

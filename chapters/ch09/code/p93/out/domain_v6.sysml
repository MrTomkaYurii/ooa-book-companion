package Delivery {
    private import ScalarValues::*;

    enum def OrderStatus { enum created; enum paid; enum preparing; enum ready; enum handedToCourier; enum delivered; enum cancelled; }
    enum def PaymentKind { enum payment; enum refund; }
    enum def VehicleType { enum foot; enum bicycle; enum car; }
    enum def PaymentMethod { enum card; enum cash; enum wallet; }

    attribute def Address {
        attribute city : String;
        attribute street : String;
        attribute building : String;
    }
    attribute def Money {
        attribute total : Real;
        attribute currency : String;
    }
    attribute def DateTime {
        attribute value : String;
    }
    attribute def OrderCode {
        attribute value : String;
    }

    part def Customer {
        attribute name : String;
        attribute phone : String;
        ref part order : Order[0..*];  // "places"
    }
    part def Order {
        attribute code : OrderCode;
        attribute number : String;
        attribute createdAt : DateTime;
        attribute paymentMethod : PaymentMethod;
        attribute status : OrderStatus default created;
        attribute total : Money;  // derived (/): the expression is the analyst's decision
        ref part customer : Customer;  // "places"
        ref part merchant : Merchant;  // "placed at"
        part items : OrderItem[1..*];  // composition "contains"
        ref part payments : Payment[0..*];  // "paid by"
        ref part delivery : Delivery;  // "delivered by"
        assert constraint I1_notEmpty { items->notEmpty() }  // check
        assert constraint I2_positiveQty { items->forAll {in i; i.qty > 0} }  // check
        assert constraint I3_nonNegativePrices { items->forAll {in i; i.price.total >= 0} }  // check
        assert constraint B6_minOrder { totalValue >= merchant.minOrder.total }  // check
        assert constraint B7_oneCurrency { items->forAll {in i; i.price.currency == merchant.minOrder.currency} and payments->forAll {in p; p.amount.currency == merchant.minOrder.currency} }  // check
        assert constraint G1_cashNoPaymentBeforeHandover { (paymentMethod == PaymentMethod::cash and status != OrderStatus::delivered) implies payments->isEmpty() }  // check
        assert constraint P1_refundNotAbovePayment { payments->select {in p; p.kind == PaymentKind::refund}->collect {in p; p.amount.total}->sum() <= payments->select {in p; p.kind == PaymentKind::payment}->collect {in p; p.amount.total}->sum() }  // check
        assert constraint P2_cancelledWithoutCharge { status == OrderStatus::cancelled implies payments->select {in p; p.kind == PaymentKind::refund}->collect {in p; p.amount.total}->sum() == payments->select {in p; p.kind == PaymentKind::payment}->collect {in p; p.amount.total}->sum() }  // check
        assert constraint G1_courierAfterReady { (status == OrderStatus::ready or status == OrderStatus::handedToCourier or status == OrderStatus::delivered) implies delivery.courier != null }  // check
        assert constraint G2_deliveredHasTime { status == OrderStatus::delivered implies delivery.actualTime != null }  // check
        assert constraint G3_timeOnlyWhenDelivered { delivery.actualTime != null implies status == OrderStatus::delivered }  // check
        assert constraint G4_cancelledWithoutCourier { status == OrderStatus::cancelled implies delivery.courier == null }  // check
        assert constraint G5_onlinePaidInFull { (paymentMethod != PaymentMethod::cash and status != OrderStatus::created and status != OrderStatus::cancelled) implies payments->select {in p; p.kind == PaymentKind::payment}->collect {in p; p.amount.total}->sum() == totalValue }  // check
        assert constraint G6_cashAfterHandover { (paymentMethod == PaymentMethod::cash and status == OrderStatus::delivered) implies payments->select {in p; p.kind == PaymentKind::payment}->collect {in p; p.amount.total}->sum() == totalValue }  // check
        // NOT CARRIED OVER U1_uniqueNumber: quantifier over the class extent — no direct counterpart
        // NOT CARRIED OVER U2_uniqueCode: quantifier over the class extent — no direct counterpart
        assert constraint G7_courierNotBeforePreparing { delivery.courier != null implies (status == OrderStatus::preparing or status == OrderStatus::ready or status == OrderStatus::handedToCourier or status == OrderStatus::delivered) }  // check
        assert constraint G8_createdWithoutPayments { status == OrderStatus::created implies payments->isEmpty() }  // check
        assert constraint G9_paidOnlyOnline { status == OrderStatus::paid implies paymentMethod != PaymentMethod::cash }  // check
        assert constraint P3_refundOnlyWhenCancelled { payments->exists {in p; p.kind == PaymentKind::refund} implies status == OrderStatus::cancelled }  // check
    }
    part def OrderItem {
        attribute qty : Integer;
        attribute price : Money;
        ref part order : Order;  // "contains"
        ref part product : Product;  // "applies"
    }
    part def Product {
        attribute name : String;
        attribute price : Money;
        ref part items : OrderItem[0..*];  // "applies"
        ref part merchant : Merchant;  // "offers"
    }
    part def Merchant {
        attribute name : String;
        attribute address : Address;
        attribute minOrder : Money;
        ref part order : Order[0..*];  // "placed at"
        part products : Product[0..*];  // composition "offers"
    }
    part def Payment {
        attribute kind : PaymentKind;
        attribute amount : Money;
        attribute time : DateTime;
        ref part order : Order;  // "paid by"
        assert constraint T2_paymentNotBeforePlacing { time.value >= order.createdAt.value }  // check
    }
    part def Delivery {
        attribute address : Address;
        attribute plannedTime : DateTime;
        attribute actualTime : DateTime[0..1];
        ref part order : Order;  // "delivered by"
        ref part courier : Courier[0..1];  // "performed by"
        assert constraint D1a_actualAfterPlaced { actualTime != null implies actualTime.value > order.createdAt.value }  // check
        assert constraint T1_plannedAfterPlacing { plannedTime.value > order.createdAt.value }  // check
    }
    part def Courier {
        attribute name : String;
        attribute transport : VehicleType;
        ref part deliveries : Delivery[0..*];  // "performed by"
        assert constraint Cr1_atMostOneActive { deliveries->select {in d; d.actualTime == null}->size() <= 1 }  // check
    }

    state def OrderLifecycle {
        entry; then BeforeCooking;
        state BeforeCooking {
            entry; then created;
            state created {
                entry action reserveProducts;
            }
            state paid {
                entry action notifyMerchant;
            }
            transition t3 first created accept PaymentConfirmed then paid;
        }
        state cancelled {
            entry action releaseReservation;
        }
        state Execution parallel {
            state Kitchen {
                entry; then preparing;
                state preparing {
                    exit action releaseKitchen;
                    // NOT CARRIED OVER: defer / courierPickedUp — there are no deferred events
                }
                state ready;
                transition t10 first preparing accept MerchantMarkedReady then ready;
            }
            state Courier {
                entry; then courierSearch;
                state courierSearch {
                    entry action offerToNearest;
                }
                state courierAssigned;
                transition t12 first courierSearch accept RejectAssignment then courierSearch;
                transition t13 first courierSearch accept after 2 [min] then courierSearch;
                transition t14 first courierSearch accept AcceptAssignment do action bindCourier then courierAssigned;
            }
        }
        state handedToCourier {
            entry action notifyCustomer;
        }
        state delivered;
        transition t4 first BeforeCooking accept Cancel then cancelled;
        transition t5 first BeforeCooking::paid accept Cancel do action refundMoney then cancelled;
        transition t6 first BeforeCooking::created accept after 15 [min] if paymentMethod != PaymentMethod::cash then cancelled;
        transition t7 first BeforeCooking::created accept MerchantAccepted if paymentMethod == PaymentMethod::cash then Execution;
        transition t8 first BeforeCooking::paid accept MerchantAccepted then Execution;
        transition t15 first Execution accept CourierPickedUp /* guard on region states — the analyst's decision */ then handedToCourier;
        transition t16 first Execution accept Cancel do action compensateMerchant then cancelled;
        transition t17 first handedToCourier accept ConfirmDelivery if paymentMethod == PaymentMethod::cash do action recordCashPayment then delivered;
        transition t18 first handedToCourier accept ConfirmDelivery if paymentMethod != PaymentMethod::cash then delivered;
        transition t19 first delivered then done;
        transition t20 first cancelled then done;
    }

    action def PlaceOrder {
        in customer : Customer;
        in merchant : Merchant;
        in items : OrderItem[1..*];
        in address : Address;
        in paymentMethod : PaymentMethod;
        out result : Order;
        assert constraint R1_notEmpty { items->notEmpty() }  // pre; check
        assert constraint R2_oneMerchant { items->forAll {in e; e.product.merchant == merchant} }  // pre; check
        assert constraint R3_positiveQty { items->forAll {in e; e.qty > 0} }  // pre; check
        assert constraint R4_minOrder { items->collect {in e; e.product.price.total * e.qty}->sum() >= merchant.minOrder.total }  // pre; check
        // NOT CARRIED OVER post Q1_newOrder: @pre/oclIsNew — no direct counterpart, a decision
        // post Q2_itemsFromCart: { result.items->size() == items->size() } — the analyst chooses the place (after the action)
        // post Q3_historicalPrices: { result.items->forAll {in i; i.price.total == i.product.price.total and i.price.currency == i.product.price.currency} } — the analyst chooses the place (after the action)
        // post Q4_deliveryWithoutCourier: { result.delivery.address.city == address.city and result.delivery.address.street == address.street and result.delivery.address.building == address.building and result.delivery.courier == null } — the analyst chooses the place (after the action)
        // post Q5_links: { result.customer == customer and result.merchant == merchant and customer.order->includes(result) } — the analyst chooses the place (after the action)
    }

    action def PayOrder {
        in order : Order;
        assert constraint R1_created { order.status == OrderStatus::created }  // pre; check
        assert constraint R2_online { order.paymentMethod != PaymentMethod::cash }  // pre; check
    }

    action def PaymentConfirmed {
        in order : Order;
        in amount : Real;
        assert constraint R1_created { order.status == OrderStatus::created }  // pre; check
        assert constraint R2_online { order.paymentMethod != PaymentMethod::cash }  // pre; check
        assert constraint R3_fullAmount { amount == order.totalValue }  // pre; check
        // post Q1_paid: { order.status == OrderStatus::paid } — the analyst chooses the place (after the action)
        // NOT CARRIED OVER post Q2_payment: @pre/oclIsNew — no direct counterpart, a decision
        // post Q3_amount: { order.payments->select {in p; p.kind == PaymentKind::payment}->collect {in p; p.amount.total}->sum() == order.totalValue } — the analyst chooses the place (after the action)
    }

    action def PaymentDeclined {
        in order : Order;
        in reason : String;
        assert constraint R1_created { order.status == OrderStatus::created }  // pre; check
        assert constraint R2_reason { reason.size() > 0 }  // pre; check
    }

    action def CancelUnpaid {
        in order : Order;
        assert constraint R1_created { order.status == OrderStatus::created }  // pre; check
        assert constraint R2_online { order.paymentMethod != PaymentMethod::cash }  // pre; check
        // post Q1_cancelled: { order.status == OrderStatus::cancelled } — the analyst chooses the place (after the action)
        // post Q2_noPayments: { order.payments->isEmpty() } — the analyst chooses the place (after the action)
    }

    action def AcceptOrder {
        in order : Order;
        assert constraint R1_canCook { order.status == OrderStatus::paid or (order.status == OrderStatus::created and order.paymentMethod == PaymentMethod::cash) }  // pre; check
        // post Q1_preparing: { order.status == OrderStatus::preparing } — the analyst chooses the place (after the action)
        // post Q2_noCourier: { order.delivery.courier == null } — the analyst chooses the place (after the action)
    }

    action def AcceptAssignment {
        in order : Order;
        in courier : Courier;
        assert constraint R1_preparing { order.status == OrderStatus::preparing }  // pre; check
        assert constraint R2_notAssigned { order.delivery.courier == null }  // pre; check
        assert constraint R3_free { courier.deliveries->forAll {in d; d.actualTime != null} }  // pre; check
        // post Q1_assigned: { order.delivery.courier == courier } — the analyst chooses the place (after the action)
        // post Q2_oneActive: { courier.deliveries->select {in d; d.actualTime == null}->size() == 1 } — the analyst chooses the place (after the action)
    }

    action def RejectAssignment {
        in order : Order;
        in courier : Courier;
        assert constraint P0_preparing { order.status == OrderStatus::preparing }  // pre; check
        assert constraint R1_notAssigned { order.delivery.courier == null }  // pre; check
        assert constraint R2_knownCourier { Courier.allInstances()->includes(courier) }  // pre; check
    }

    action def MarkReady {
        in order : Order;
        assert constraint R1_preparing { order.status == OrderStatus::preparing }  // pre; check
        assert constraint R2_courierAssigned { order.delivery.courier != null }  // pre; check
        // post Q1_ready: { order.status == OrderStatus::ready } — the analyst chooses the place (after the action)
    }

    action def PickUpOrder {
        in order : Order;
        in courier : Courier;
        in code : String;
        assert constraint R1_ready { order.status == OrderStatus::ready }  // pre; check
        assert constraint R2_ownCourier { order.delivery.courier == courier }  // pre; check
        assert constraint R3_code { order.code.value == code }  // pre; check
        // post Q1_handedOver: { order.status == OrderStatus::handedToCourier } — the analyst chooses the place (after the action)
    }

    action def ConfirmDelivery {
        in order : Order;
        in code : String;
        assert constraint R1_handedOver { order.status == OrderStatus::handedToCourier }  // pre; check
        assert constraint R2_code { order.code.value == code }  // pre; check
        // post Q1_delivered: { order.status == OrderStatus::delivered and order.delivery.actualTime != null } — the analyst chooses the place (after the action)
        // post Q2_paidInFull: { order.payments->select {in p; p.kind == PaymentKind::payment}->collect {in p; p.amount.total}->sum() == order.totalValue } — the analyst chooses the place (after the action)
        // NOT CARRIED OVER post Q3_cashRecorded: @pre/oclIsNew — no direct counterpart, a decision
    }

    action def CancelOrder {
        in order : Order;
        assert constraint R1_customerMayCancel { order.status == OrderStatus::created or order.status == OrderStatus::paid }  // pre; check
        // post Q1_cancelled: { order.status == OrderStatus::cancelled } — the analyst chooses the place (after the action)
        // NOT CARRIED OVER post Q2_refund: @pre/oclIsNew — no direct counterpart, a decision
    }

    action def CancelByOperator {
        in order : Order;
        in reason : String;
        assert constraint R1_preparingOrReady { order.status == OrderStatus::preparing or order.status == OrderStatus::ready }  // pre; check
        assert constraint R2_reason { reason.size() > 0 }  // pre; check
        // post Q1_cancelled: { order.status == OrderStatus::cancelled } — the analyst chooses the place (after the action)
        // post Q2_courierReleased: { order.delivery.courier == null } — the analyst chooses the place (after the action)
    }
}

"""Section 8.2. Postconditions and invariants of the analysis model (contracts_v6.ct, delivery_v7.ocl) as code checks.

Every check has the name of the corresponding model constraint (Q… — postcondition, G…, P…, T… etc. — invariant),
so a violation message traces back to OCL. Modes: POST — postconditions, INV — invariants after every system
operation. The checks do not change state and are not part of the implementation (not mutated by mutate.py).
"""
POST = False
INV = False


class ContractViolation(AssertionError):
    def __init__(self, names):
        super().__init__(", ".join(names))
        self.names = list(names)


def _paid(o):
    return sum(p.amount.total for p in o.payments if p.kind.value == "payment")


def _refunded(o):
    return sum(p.amount.total for p in o.payments if p.kind.value == "refund")


def snapshot_before(s, operation, arguments):
    o = next((a for a in arguments if type(a).__name__ == "Order"), None)
    if o is None:
        return {}
    return {"status": o.status.value, "payments_before": len(o.payments)}


# ------------------------------------------------------------------------------------- postconditions
def postconditions(name, arguments, pre, r):
    a = arguments
    o = r if name == "place_order" else next((x for x in a if type(x).__name__ == "Order"), None)
    q = []
    if name == "place_order":
        customer, merchant, items, address, _ = a
        d = o.delivery
        q = [("Q1_newOrder", o.status.value == "created"),
             ("Q2_itemsFromCart", len(o.items) == len(items)),
             ("Q3_historicalPrices", all(i.price == i.product.price for i in o.items)),
             ("Q4_deliveryWithoutCourier", d is not None and d.address == address and d.courier is None),
             ("Q5_links", o.customer is customer and o.merchant is merchant and o in customer.orders)]
    elif name == "payment_confirmed":
        q = [("Q1_paid", o.status.value == "paid"), ("Q2_payment", len(o.payments) == pre["payments_before"] + 1),
             ("Q3_amount", _paid(o) == o.total_value())]
    elif name == "cancel_unpaid":
        q = [("Q1_cancelled", o.status.value == "cancelled"), ("Q2_noPayments", not o.payments)]
    elif name == "accept_order":
        q = [("Q1_preparing", o.status.value == "preparing"), ("Q2_noCourier", o.delivery.courier is None)]
    elif name == "accept_assignment":
        c = a[1]
        q = [("Q1_assigned", o.delivery.courier is c),
             ("Q2_oneActive", sum(1 for d in c.deliveries if d.actual_time is None) == 1)]
    elif name == "mark_ready":
        q = [("Q1_ready", o.status.value == "ready")]
    elif name == "pick_up_order":
        q = [("Q1_handedOver", o.status.value == "handedToCourier")]
    elif name == "confirm_delivery":
        q = [("Q1_delivered", o.status.value == "delivered" and o.delivery.actual_time is not None),
             ("Q2_paidInFull", _paid(o) == o.total_value()),
             ("Q3_cashRecorded", o.payment_method.value != "cash" or len(o.payments) == pre["payments_before"] + 1)]
    elif name == "cancel_order":
        q = [("Q1_cancelled", o.status.value == "cancelled"),
             ("Q2_refund", pre["status"] != "paid" or any(
                 p.kind.value == "refund" and p.amount.total == o.total_value() for p in o.payments))]
    elif name == "cancel_by_operator":
        q = [("Q1_cancelled", o.status.value == "cancelled"), ("Q2_courierReleased", o.delivery.courier is None)]
    return [n for n, ok in q if not ok]


# ------------------------------------------------------------------------------------- invariants
def invariants(orders, couriers):
    """Names of violated invariants of delivery_v7.ocl (and "multiplicity") for a set of orders and couriers."""
    out = set()
    ready_states = {"ready", "handedToCourier", "delivered"}
    for o in orders:
        s, d = o.status.value, o.delivery
        if d is None or not o.items or o.customer is None or o.merchant is None:
            out.add("multiplicity")
        cur = o.merchant.min_order.currency if o.merchant else None
        chk = {
            "I1_notEmpty": len(o.items) > 0,
            "I2_positiveQty": all(i.qty > 0 for i in o.items),
            "I3_nonNegativePrices": all(i.price.total >= 0 for i in o.items),
            "B6_minOrder": o.total_value() >= o.merchant.min_order.total,
            "B7_oneCurrency": all(i.price.currency == cur for i in o.items) and all(p.amount.currency == cur for p in o.payments),
            "K1_fourDigits": len(o.code) == 4 and o.code.isdigit(),
            "G1_cashNoPaymentBeforeHandover": not (o.payment_method.value == "cash" and s != "delivered") or not o.payments,
            "P1_refundNotAbovePayment": _refunded(o) <= _paid(o),
            "P2_cancelledWithoutCharge": s != "cancelled" or _refunded(o) == _paid(o),
            "G5_onlinePaidInFull": not (o.payment_method.value != "cash" and s not in ("created", "cancelled"))
            or _paid(o) == o.total_value(),
            "G6_cashAfterHandover": not (o.payment_method.value == "cash" and s == "delivered")
            or _paid(o) == o.total_value(),
            "G8_createdWithoutPayments": s != "created" or not o.payments,
            "G9_paidOnlyOnline": s != "paid" or o.payment_method.value != "cash",
            "P3_refundOnlyWhenCancelled": not any(p.kind.value == "refund" for p in o.payments) or s == "cancelled",
            "T2_paymentNotBeforePlacing": all(p.time >= o.created_at for p in o.payments),
        }
        if d is not None:
            chk.update({
                "D1a_actualAfterPlaced": d.actual_time is None or d.actual_time > o.created_at,
                "G1_courierAfterReady": s not in ready_states or d.courier is not None,
                "G2_deliveredHasTime": s != "delivered" or d.actual_time is not None,
                "G3_timeOnlyWhenDelivered": d.actual_time is None or s == "delivered",
                "G4_cancelledWithoutCourier": s != "cancelled" or d.courier is None,
                "T1_plannedAfterPlacing": d.planned_time > o.created_at,
                "G7_courierNotBeforePreparing": d.courier is None or s in ready_states | {"preparing"},
            })
        out |= {n for n, ok in chk.items() if not ok}
    numbers = [o.number for o in orders]
    codes = [o.code for o in orders]
    if len(set(numbers)) != len(numbers):
        out.add("U1_uniqueNumber")
    if len(set(codes)) != len(codes):
        out.add("U2_uniqueCode")
    for c in couriers:
        if sum(1 for d in c.deliveries if d.actual_time is None) > 1:
            out.add("Cr1_atMostOneActive")
    return sorted(out)


def after(s, name, arguments, pre, result):
    names = []
    if POST:
        names += postconditions(name, arguments, pre, result)
    if INV:
        names += invariants(s.repository.orders, s.couriers)
    if names:
        raise ContractViolation(names)

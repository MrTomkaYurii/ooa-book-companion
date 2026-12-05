"""Change B (order weight) in the procedural version: data are dictionaries, behaviour is separate functions that mutate shared state."""
from decimal import Decimal

DISCOUNT_THRESHOLD = Decimal("500")
DISCOUNT_PERCENT = Decimal("0.10")
DELIVERY_FEE = Decimal("49")
FREE_DELIVERY_THRESHOLD = Decimal("500")


def compute_total(order):
    total = Decimal("0")
    for item in order["items"]:
        total += item["price"] * item["qty"]
    order["total"] = total                      # mutation of shared state


def apply_discount(order):
    if order["total"] >= DISCOUNT_THRESHOLD:
        order["discount"] = (order["total"] * DISCOUNT_PERCENT).quantize(Decimal("0.01"))
    else:
        order["discount"] = Decimal("0")


def add_delivery(order):
    after_discount = order["total"] - order["discount"]
    if order["pickup"] or after_discount >= FREE_DELIVERY_THRESHOLD:
        order["delivery"] = Decimal("0")
    else:
        order["delivery"] = DELIVERY_FEE
    order["amount_due"] = after_discount + order["delivery"]


def handle(order):
    compute_total(order)                     # the order of calls matters:
    apply_discount(order)                 # each function relies
    add_delivery(order)                    # on the result of the previous one
    return order["amount_due"]


def compute_weight(order):                     # change B: new function
    weight = 0
    for item in order["items"]:
        weight += item["weight_g"] * item["qty"]   # a new field in the item dictionary
    order["weight_g"] = weight
    return weight

"""Change B (order weight) in the functional version: immutable data, pure functions, rules are higher-order functions."""
from decimal import Decimal
from functools import reduce
from typing import Callable, NamedTuple


class Item(NamedTuple):
    name: str
    price: Decimal
    qty: int
    weight_g: int = 0                                 # change B: new field


class Order(NamedTuple):
    items: tuple
    pickup: bool = False


Rule = Callable[[Decimal], Decimal]            # a discount rule is just a function


def total(order: Order) -> Decimal:
    return reduce(lambda acc, it: acc + it.price * it.qty, order.items, Decimal("0"))


def threshold_discount(threshold: Decimal, share: Decimal) -> Rule:
    return lambda s: (s * share).quantize(Decimal("0.01")) if s >= threshold else Decimal("0")


def delivery(subtotal: Decimal, threshold: Decimal) -> Callable[[Order, Decimal], Decimal]:
    return lambda order, s: Decimal("0") if order.pickup or s >= threshold else subtotal


def amount_due(order: Order, rule: Rule, fare) -> Decimal:
    s = total(order)
    after_discount = s - rule(s)
    return after_discount + fare(order, after_discount)


def weight(order: Order) -> int:                     # change B: new function
    return sum(it.weight_g * it.qty for it in order.items)

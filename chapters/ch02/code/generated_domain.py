"""Generated from platform.uml by a model-to-text transformation (section 2.1)."""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum


class OrderStatus(Enum):
    created = "created"
    paid = "paid"
    preparing = "preparing"
    handedToCourier = "handedToCourier"
    delivered = "delivered"
    cancelled = "cancelled"


@dataclass(frozen=True)
class Money:
    amount: float
    currency: str


@dataclass
class Customer:
    name: str
    phone: str
    order: list[Order] = field(default_factory=list)  # association "places" [0..*]


@dataclass
class Order:
    number: str
    status: OrderStatus
    customer: Customer  # association "places" [1..1]
    merchant: Merchant  # association "placed at" [1..1]
    items: list[OrderItem] = field(default_factory=list)  # composition "contains" [1..*]
    # /total : Money — derived attribute: implement as a method


@dataclass
class OrderItem:
    qty: int
    price: Money
    order: Order  # composition "contains" [1..1]
    product: Product  # association "applies" [1..1]


@dataclass
class Product:
    name: str
    price: Money
    merchant: Merchant  # composition "offers" [1..1]
    items: list[OrderItem] = field(default_factory=list)  # association "applies" [0..*]


@dataclass
class Merchant:
    name: str
    minOrder: Money | None = None
    order: list[Order] = field(default_factory=list)  # association "placed at" [0..*]
    products: list[Product] = field(default_factory=list)  # composition "offers" [0..*]

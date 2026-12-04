"""Section 1.4 (version 2: merchant minimum order amount). Implementation of the system operation place_order (UC1) according to the design model."""
from dataclasses import dataclass
from enum import Enum


class PreconditionViolation(Exception):
    pass


@dataclass(frozen=True)
class Money:
    kopiykas: int
    currency: str = "UAH"

    def plus(self, other: "Money") -> "Money":
        if other.currency != self.currency:
            raise ValueError("different currencies")
        return Money(self.kopiykas + other.kopiykas, self.currency)

    def multiply(self, n: int) -> "Money":
        return Money(self.kopiykas * n, self.currency)


class OrderStatus(Enum):
    CREATED = "created"
    PAID = "paid"
    CANCELLED = "cancelled"


@dataclass
class Product:
    id: str
    name: str
    price: Money
    merchant_id: str


@dataclass
class Merchant:
    id: str
    name: str
    min_order: Money


@dataclass(frozen=True)
class OrderItem:
    product_id: str
    qty: int
    price: Money                      # historical price at the time of ordering

    def subtotal(self) -> Money:
        return self.price.multiply(self.qty)


class Order:
    def __init__(self, number: str, customer_id: str, merchant_id: str):
        self._number = number
        self._customer_id = customer_id
        self._merchant_id = merchant_id
        self._status: OrderStatus | None = None     # no status before placing
        self._items: list[OrderItem] = []

    number = property(lambda self: self._number)
    customer_id = property(lambda self: self._customer_id)
    merchant_id = property(lambda self: self._merchant_id)
    status = property(lambda self: self._status)
    items = property(lambda self: tuple(self._items))

    def add(self, product: Product, qty: int) -> None:
        if self._status is not None:
            raise PreconditionViolation("the order has already been placed")
        if qty <= 0:
            raise PreconditionViolation(f"quantity must be positive: {qty}")
        if product.merchant_id != self._merchant_id:
            raise PreconditionViolation(f"product “{product.name}” does not belong to merchant {self._merchant_id}")
        self._items.append(OrderItem(product.id, qty, product.price))

    def place(self, min_order: Money) -> None:
        if not self._items:
            raise PreconditionViolation("an order must contain at least one item")
        if self.total().kopiykas < min_order.kopiykas:                       # R5 (new)
            raise PreconditionViolation("the order amount is below the merchant's minimum")
        self._status = OrderStatus.CREATED

    def total(self) -> Money:
        s = Money(0)
        for it in self._items:
            s = s.plus(it.subtotal())
        return s


class Catalog:
    def __init__(self, products: list[Product]):
        self._products = {t.id: t for t in products}

    def find_product(self, product_id: str) -> Product:
        if product_id not in self._products:
            raise PreconditionViolation(f"product {product_id} is not in the catalogue")
        return self._products[product_id]


class MerchantRepository:
    def __init__(self, merchants: list[Merchant]):
        self._merchants = {it.id: it for it in merchants}

    def find_merchant(self, merchant_id: str) -> Merchant:
        if merchant_id not in self._merchants:
            raise PreconditionViolation(f"merchant {merchant_id} is not registered")
        return self._merchants[merchant_id]


class OrderRepository:
    def __init__(self):
        self._records: dict[str, Order] = {}
        self._counter = 1023

    def next_number(self) -> str:
        self._counter += 1
        return str(self._counter)

    def save(self, order: Order) -> None:
        self._records[order.number] = order


class CheckoutController:
    """System operation controller (GRASP "Controller"): receives the event from the UI and delegates it."""

    def __init__(self, catalog: Catalog, order: OrderRepository, merchants: MerchantRepository):
        self._catalog = catalog
        self._order = order
        self._merchants = merchants

    def place_order(self, customer_id: str, merchant_id: str,
                            lines: list[tuple[str, int]]) -> Order:
        if not lines:
            raise PreconditionViolation("the cart is empty")
        order = Order(self._order.next_number(), customer_id, merchant_id)
        for product_id, qty in lines:
            order.add(self._catalog.find_product(product_id), qty)
        order.place(self._merchants.find_merchant(merchant_id).min_order)
        self._order.save(order)
        return order

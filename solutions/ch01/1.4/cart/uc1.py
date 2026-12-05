"""Exercise 1.4-4 (version 3: the cart persists between sessions; based on version 2 with the minimum order). The system operation place_order (UC1) implemented from the design model."""
import json
from dataclasses import dataclass
from enum import Enum
from pathlib import Path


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


@dataclass(frozen=True)
class CartItem:
    product_id: str
    qty: int


class Cart:
    """A domain concept: a customer's cart for one merchant, living between sessions."""

    def __init__(self, customer_id: str, merchant_id: str, items: list[CartItem] | None = None):
        self._customer_id = customer_id
        self._merchant_id = merchant_id
        self._items: dict[str, CartItem] = {it.product_id: it for it in items or []}

    customer_id = property(lambda self: self._customer_id)
    merchant_id = property(lambda self: self._merchant_id)
    items = property(lambda self: tuple(self._items.values()))

    def add(self, product: Product, qty: int) -> None:
        if qty <= 0:                                                            # C2
            raise PreconditionViolation(f"quantity must be positive: {qty}")
        if product.merchant_id != self._merchant_id:                                  # C3
            raise PreconditionViolation(f"the cart holds products of merchant {self._merchant_id}, not {product.merchant_id}")
        before = self._items.get(product.id)                                            # CP2
        self._items[product.id] = CartItem(product.id, qty + (before.qty if before else 0))

    def total(self, catalog: "Catalog") -> Money:
        """Derived attribute /total: the subtotal at CURRENT prices (the cart does not fix prices — P3)."""
        s = Money(0)
        for it in self._items.values():
            s = s.plus(catalog.find_product(it.product_id).price.multiply(it.qty))
        return s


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
            raise PreconditionViolation("the order total is below the merchant's minimum")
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


class CartRepository:
    """Pure fabrication: keeping carts between sessions (a JSON file here; a database in a system)."""

    def __init__(self, file: Path):
        self._file = Path(file)

    def _read(self) -> dict:
        return json.loads(self._file.read_text(encoding="utf-8")) if self._file.exists() else {}

    def find(self, customer_id: str) -> Cart | None:
        d = self._read().get(customer_id)
        return None if d is None else Cart(customer_id, d["merchant_id"],
                                             [CartItem(t, c) for t, c in d["items"]])

    def save(self, c: Cart) -> None:
        data = self._read()
        data[c.customer_id] = {"merchant_id": c.merchant_id, "items": [[it.product_id, it.qty] for it in c.items]}
        self._file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def delete(self, customer_id: str) -> None:
        data = self._read()
        data.pop(customer_id, None)
        self._file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


class OrderRepository:
    def __init__(self):
        self._records: dict[str, Order] = {}
        self._counter = 1023

    def next_number(self) -> str:
        self._counter += 1
        return str(self._counter)

    def save(self, o: Order) -> None:
        self._records[o.number] = o


class CartController:
    """Controller of the system operation add_to_cart (it now changes the domain state)."""

    def __init__(self, catalog: Catalog, carts: CartRepository):
        self._catalog = catalog
        self._carts = carts

    def add_to_cart(self, customer_id: str, product_id: str, qty: int) -> Cart:
        product = self._catalog.find_product(product_id)                                   # C1
        c = self._carts.find(customer_id) or Cart(customer_id, product.merchant_id)      # CP1
        c.add(product, qty)                                                     # C2, C3, CP2
        self._carts.save(c)
        return c


class CheckoutController:
    """Controller of the system operation (GRASP Controller): receives the event from the interface and delegates it."""

    def __init__(self, catalog: Catalog, orders: OrderRepository, merchants: MerchantRepository,
                 carts: CartRepository):
        self._catalog = catalog
        self._orders = orders
        self._merchants = merchants
        self._carts = carts

    def place_order(self, customer_id: str) -> Order:
        cart = self._carts.find(customer_id)
        if cart is None or not cart.items:                                       # R1
            raise PreconditionViolation("the cart is empty")
        o = Order(self._orders.next_number(), customer_id, cart.merchant_id)
        for it in cart.items:
            o.add(self._catalog.find_product(it.product_id), it.qty)            # R4, P2, P3
        o.place(self._merchants.find_merchant(cart.merchant_id).min_order)   # R5, P4
        self._orders.save(o)
        self._carts.delete(customer_id)                                             # P6
        return o

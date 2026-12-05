class Product:
    def __init__(self, product_id, name, price_in_kopiykas, seller_id):
        self.product_id = product_id
        self.name = name
        self.price_in_kopiykas = price_in_kopiykas
        self.seller_id = seller_id


class Merchant:
    def __init__(self, merchant_id, name, minimum_amount_in_kopiykas):
        self.merchant_id = merchant_id
        self.name = name
        self.minimum_amount_in_kopiykas = minimum_amount_in_kopiykas


class Customer:
    def __init__(self, customer_id, username, delivery_address):
        self.customer_id = customer_id
        self.username = username
        self.delivery_address = delivery_address


class Order:
    def __init__(self, order_number, status, total_amount, creation_date, cart, merchant):
        self.order_number = order_number
        self.status = status
        self.total_amount = total_amount
        self.creation_date = creation_date
        self.cart = cart
        self.merchant = merchant


class Cart:
    def __init__(self, items, total_amount, merchant):
        self.items = items  # List of (product_id, quantity)
        self.total_amount = total_amount
        self.merchant = merchant


class Courier:
    def __init__(self, courier_id, name, contact_info):
        self.courier_id = courier_id
        self.name = name
        self.contact_info = contact_info


class OrderService:
    def __init__(self, products, merchants):
        self.products = {p.product_id: p for p in products}
        self.merchants = {m.merchant_id: m for m in merchants}
        self.orders = {}
        self.next_order_number = 1000

    def create_order(self, cart, customer):
        # Functional: An order is created in the "created" state with items and historical prices
        # Functional: The products are reserved
        # Functional: The customer sees the order number
        # Security: Only authenticated customers can place orders
        # Security: Products are reserved only after order creation
        # Usability: The customer is shown the order number and can proceed to payment
        # Usability: The system provides clear feedback on order status
        # Maintainability: The system can handle future changes in merchant minimum order amounts

        # Check if cart is valid
        if not self._validate_order(cart):
            raise ValueError("Invalid cart")

        # Create order
        order_number = f"ORD-{self.next_order_number}"
        self.next_order_number += 1
        order = Order(order_number, "created", cart.total_amount, datetime.now(), cart, cart.merchant)
        self.orders[order_number] = order
        return order

    def validate_order(self, cart, merchant):
        # Functional: Check if order amount >= merchant's minimum amount
        # Security: Only authenticated customers can place orders
        # Maintainability: The system can handle future changes in merchant minimum order amounts
        if cart.total_amount < merchant.minimum_amount_in_kopiykas:
            return False
        return True

    def reserve_products(self, products):
        # Functional: The products are reserved
        # Security: Products are reserved only after order creation
        for product_id, quantity in products:
            product = self.products.get(product_id)
            if not product:
                raise ValueError(f"Product with ID {product_id} not found")
            # In a real system, we would update the product's availability
        return True


class PaymentService:
    def process_payment(self, order):
        # Functional: Process payment for the order
        # Usability: The customer is shown the order number and can proceed to payment
        # Security: Only authenticated customers can place orders
        # Maintainability: The system can handle future changes in payment methods
        # In a real system, we would interact with a payment gateway
        return True


def create_system(products, sellers):
    # Contract: create_system(products, sellers)
    # Contract: place_order(customer_id, seller_id, lines) -> order
    # Preconditions:
    # P1: Customer is authenticated
    # P2: Cart contains products of one merchant
    # Atomicity Requirement: The entire operation (order creation and product reservation) is atomic
    # If any precondition is violated, the method must raise an exception and leave the state unchanged

    # Convert products and sellers to objects
    product_objects = []
    for product_id, name, price_in_kopiykas, seller_id in products:
        product = Product(product_id, name, price_in_kopiykas, seller_id)
        product_objects.append(product)

    merchant_objects = []
    for merchant_id, name, minimum_amount_in_kopiykas in sellers:
        merchant = Merchant(merchant_id, name, minimum_amount_in_kopiykas)
        merchant_objects.append(merchant)

    # Create order service
    order_service = OrderService(product_objects, merchant_objects)
    return order_service

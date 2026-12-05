class Customer:
    def __init__(self, customer_id, name, authentication_status):
        self.customer_id = customer_id
        self.name = name
        self.authentication_status = authentication_status


class Merchant:
    def __init__(self, merchant_id, name, minimum_order_amount):
        self.merchant_id = merchant_id
        self.name = name
        self.minimum_order_amount = minimum_order_amount


class Product:
    def __init__(self, product_id, name, price):
        self.product_id = product_id
        self.name = name
        self.price = price


class Cart:
    def __init__(self, customer_id, merchant_id):
        self.customer_id = customer_id
        self.merchant_id = merchant_id
        self.items = []
        self.total_amount = 0.0

    def add_item(self, product, quantity):
        self.items.append((product, quantity))
        self.total_amount += product.price * quantity


class Order:
    def __init__(self, order_number, order_state, historical_prices, delivery_address, cart, merchant, products):
        self.order_number = order_number
        self.order_state = order_state
        self.historical_prices = historical_prices
        self.delivery_address = delivery_address
        self.cart = cart
        self.merchant = merchant
        self.products = products


class Courier:
    def __init__(self, courier_id, name):
        self.courier_id = courier_id
        self.name = name


class OrderManager:
    def __init__(self, customers, merchants, products, carts, orders, couriers, cart_validators, payment_processors, notification_services, logger):
        self.customers = customers
        self.merchants = merchants
        self.products = products
        self.carts = carts
        self.orders = orders
        self.couriers = couriers
        self.cart_validators = cart_validators
        self.payment_processors = payment_processors
        self.notification_services = notification_services
        self.logger = logger

    def place_order(self, customer_id, seller_id, lines):
        # P1.1: The customer is authenticated.
        customer = self.customers.get(customer_id)
        if not customer.authentication_status:
            raise Exception("Customer is not authenticated")

        # P1.2: The cart contains products from one merchant.
        # P1.3: The cart's total amount is not less than the merchant's minimum order amount.
        cart = Cart(customer_id, seller_id)
        for product_id, quantity in lines:
            product = self.products.get(product_id)
            if product.merchant_id != seller_id:
                raise Exception("Cart contains products from multiple merchants")
            cart.add_item(product, quantity)

        merchant = self.merchants.get(seller_id)
        if cart.total_amount < merchant.minimum_order_amount:
            raise Exception("Cart's total amount is less than the merchant's minimum order amount")

        # Validate cart
        if not self.cart_validators.validate_cart(cart, merchant):
            raise Exception("Cart validation failed")

        # Reserve products
        if not self.reserve_products([product for product, _ in cart.items]):
            raise Exception("Product reservation failed")

        # Process payment
        if not self.payment_processors.process_payment(cart):
            raise Exception("Payment processing failed")

        # Create order
        order = Order(
            order_number="ORD" + str(len(self.orders) + 1),
            order_state="created",
            historical_prices=[cart.total_amount],
            delivery_address="Default Address",
            cart=cart,
            merchant=merchant,
            products=[product for product, _ in cart.items]
        )

        self.orders.append(order)

        # Log order creation
        self.logger.log_order_creation(order)

        # Notify customer
        self.notification_services.send_order_confirmation(customer, order)

        return order

    def reserve_products(self, products):
        # Simulate product reservation
        return True

    def log_order_creation(self, order):
        # Simulate logging
        print(f"Order {order.order_number} created")


class CartValidator:
    def validate_cart(self, cart, merchant):
        # Simulate cart validation
        return True


class PaymentProcessor:
    def process_payment(self, cart):
        # Simulate payment processing
        return True


class NotificationService:
    def send_order_confirmation(self, customer, order):
        # Simulate sending order confirmation
        print(f"Order {order.order_number} confirmed for customer {customer.name}")


class Logger:
    def log_order_creation(self, order):
        # Simulate logging
        print(f"Logged order creation for {order.order_number}")


def create_system(products, sellers):
    customers = {}
    merchants = {}
    products_dict = {}
    carts = []
    orders = []
    couriers = []
    cart_validators = CartValidator()
    payment_processors = PaymentProcessor()
    notification_services = NotificationService()
    logger = Logger()

    # Create merchants
    for seller_id, name, minimum_amount in sellers:
        merchants[seller_id] = Merchant(seller_id, name, minimum_amount)

    # Create products
    for product_id, name, price, seller_id in products:
        products_dict[product_id] = Product(product_id, name, price)

    # Create customers (assuming customer_id is not provided, default to 1)
    customers[1] = Customer(1, "Default Customer", True)

    order_manager = OrderManager(
        customers,
        merchants,
        products_dict,
        carts,
        orders,
        couriers,
        cart_validators,
        payment_processors,
        notification_services,
        logger
    )

    return order_manager

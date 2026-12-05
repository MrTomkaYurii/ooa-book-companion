class Customer:
    def __init__(self, customer_id, name, address):
        self.customer_id = customer_id
        self.name = name
        self.address = address

    def authenticate(self):
        # P1: Customer is authenticated
        return True  # Assume authentication is always successful for this example


class Merchant:
    def __init__(self, merchant_id, name, minimum_order_amount):
        self.merchant_id = merchant_id
        self.name = name
        self.minimum_order_amount = minimum_order_amount

    def get_minimum_order_amount(self):
        return self.minimum_order_amount


class Product:
    def __init__(self, product_id, name, price, seller_id):
        self.product_id = product_id
        self.name = name
        self.price = price
        self.seller_id = seller_id
        self.reserved = False

    def reserve(self):
        # Reserve product
        self.reserved = True
        return True

    def unreserve(self):
        # Unreserve product
        self.reserved = False
        return True


class Order:
    def __init__(self, order_number, customer_id, merchant_id, items, total_price, creation_date):
        self.order_number = order_number
        self.customer_id = customer_id
        self.merchant_id = merchant_id
        self.items = items
        self.total_price = total_price
        self.creation_date = creation_date
        self.status = "created"


class Cart:
    def __init__(self, customer_id, merchant_id):
        self.customer_id = customer_id
        self.merchant_id = merchant_id
        self.items = []  # List of (product_id, quantity)
        self.total_amount = 0

    def get_items(self):
        return self.items

    def get_total_amount(self):
        return self.total_amount

    def add_product(self, product_id, quantity, product_price):
        self.items.append((product_id, quantity))
        self.total_amount += product_price * quantity


class Courier:
    def __init__(self, name, contact_info):
        self.name = name
        self.contact_info = contact_info


class System:
    def __init__(self, products, sellers):
        self.customers = {}
        self.merchants = {}
        self.products = {}
        self.carts = {}
        self.orders = {}
        self.next_order_number = 1

        # Initialize products and sellers
        for product_id, name, price, seller_id in products:
            self.products[product_id] = Product(product_id, name, price, seller_id)

        for merchant_id, name, minimum_amount in sellers:
            self.merchants[merchant_id] = Merchant(merchant_id, name, minimum_amount)

    def place_order(self, customer_id, seller_id, lines):
        # P1: Customer is authenticated
        if customer_id not in self.customers or not self.customers[customer_id].authenticate():
            raise Exception("Authentication failed")

        # P2: Cart contains products from one merchant
        if seller_id not in self.merchants:
            raise Exception("Seller not found")

        if customer_id not in self.carts:
            self.carts[customer_id] = Cart(customer_id, seller_id)

        cart = self.carts[customer_id]

        # Check if all products belong to the seller
        for product_id, quantity in lines:
            if product_id not in self.products or self.products[product_id].seller_id != seller_id:
                raise Exception("Cart contains products from different merchants")

        # P3: Order amount is not less than merchant's minimum amount
        total_amount = 0
        for product_id, quantity in lines:
            product = self.products[product_id]
            total_amount += product.price * quantity

        if total_amount < self.merchants[seller_id].get_minimum_order_amount():
            raise Exception(f"Order amount is below the minimum required by the merchant: {self.merchants[seller_id].get_minimum_order_amount()}")

        # Reserve products
        for product_id, quantity in lines:
            product = self.products[product_id]
            for _ in range(quantity):
                if not product.reserve():
                    raise Exception("Failed to reserve product")

        # Create order
        order_number = f"ORDER-{self.next_order_number}"
        self.next_order_number += 1
        order = Order(order_number, customer_id, seller_id, lines, total_amount, datetime.now())

        # Functional postconditions
        # - Order is stored in "created" state with items and historical prices
        self.orders[order_number] = order
        # - Products are reserved
        # - Customer sees order number

        # Return the order
        return order

    def show_order_contents(self, order_number):
        # Show order contents
        if order_number not in self.orders:
            return False
        return True

    def confirm_checkout(self):
        # Confirm checkout
        return True

    def check_minimum_order_amount(self, seller_id, total_amount):
        # Check if order amount meets merchant's minimum
        if seller_id not in self.merchants:
            return False
        return total_amount >= self.merchants[seller_id].get_minimum_order_amount()

    def create_order(self, order_number, customer_id, seller_id, items, total_price):
        # Create order
        return True

    def show_order_number(self, order_number):
        # Show order number
        return True

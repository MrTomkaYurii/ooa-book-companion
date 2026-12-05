class Order:
    def __init__(self, order_id, customer_id, seller_id, lines, total_amount):
        self.order_id = order_id
        self.customer_id = customer_id
        self.seller_id = seller_id
        self.lines = lines
        self.total_amount = total_amount
        self.status = "created"


class OrderSystem:
    def __init__(self):
        self.products = {}
        self.sellers = {}
        self.orders = {}
        self.next_order_id = 1

    def add_products(self, products):
        for product_id, name, price, seller_id in products:
            self.products[product_id] = {"name": name, "price": price, "seller_id": seller_id}

    def add_sellers(self, sellers):
        for seller_id, name, minimum_amount in sellers:
            self.sellers[seller_id] = {"name": name, "minimum_amount": minimum_amount}

    def place_order(self, customer_id, seller_id, lines):
        if seller_id not in self.sellers:
            raise ValueError("Seller does not exist")
        if not self.products:
            raise ValueError("No products available")
        if not lines:
            raise ValueError("No items in the order")
        if len(set(product["seller_id"] for product_id, quantity in lines for product in [self.products[product_id]])) != 1:
            raise ValueError("Order contains products from multiple sellers")
        if seller_id not in self.sellers:
            raise ValueError("Seller does not exist")
        seller = self.sellers[seller_id]
        total_amount = 0
        for product_id, quantity in lines:
            if product_id not in self.products:
                raise ValueError("Product does not exist")
            product = self.products[product_id]
            if product["seller_id"] != seller_id:
                raise ValueError("Product does not belong to the selected seller")
            total_amount += product["price"] * quantity
        if total_amount < seller["minimum_amount"]:
            raise ValueError(f"Order amount must be at least {seller['minimum_amount']} kopiykas")
        order_id = self.next_order_id
        self.next_order_id += 1
        order = Order(order_id, customer_id, seller_id, lines, total_amount)
        self.orders[order_id] = order
        return order


def create_system(products, sellers):
    system = OrderSystem()
    system.add_products(products)
    system.add_sellers(sellers)
    return system

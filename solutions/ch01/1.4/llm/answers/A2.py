class Order:
    def __init__(self, order_id, customer_id, seller_id, lines, total_amount, delivery_address):
        self.order_id = order_id
        self.customer_id = customer_id
        self.seller_id = seller_id
        self.lines = lines
        self.total_amount = total_amount
        self.delivery_address = delivery_address
        self.status = "created"


class OrderSystem:
    def __init__(self):
        self.customers = {}
        self.sellers = {}
        self.products = {}
        self.orders = {}
        self.next_order_id = 1

    def create_system(self, products, sellers):
        for product_id, name, price, seller_id in products:
            self.products[product_id] = {"name": name, "price": price, "seller_id": seller_id}
        for seller_id, name, min_amount in sellers:
            self.sellers[seller_id] = {"name": name, "minimum_amount": min_amount}
        return self

    def place_order(self, customer_id, seller_id, lines):
        if customer_id not in self.customers:
            raise ValueError("Customer not authenticated")
        if seller_id not in self.sellers:
            raise ValueError("Seller not found")
        if not lines:
            raise ValueError("No items in order")
        if len(set(product["seller_id"] for product_id, quantity in lines for product in [self.products[product_id]])) != 1:
            raise ValueError("Order contains products from multiple sellers")
        seller = self.sellers[seller_id]
        total_amount = 0
        for product_id, quantity in lines:
            product = self.products[product_id]
            if product["seller_id"] != seller_id:
                raise ValueError("Order contains products from multiple sellers")
            total_amount += product["price"] * quantity
        if total_amount < seller["minimum_amount"]:
            raise ValueError(f"Order amount {total_amount} is less than minimum required {seller['minimum_amount']}")
        order_id = self.next_order_id
        self.next_order_id += 1
        order = Order(order_id, customer_id, seller_id, lines, total_amount, "default delivery address")
        self.orders[order_id] = order
        return order


def create_system(products, sellers):
    system = OrderSystem()
    system.create_system(products, sellers)
    return system

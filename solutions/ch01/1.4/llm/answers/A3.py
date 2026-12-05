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
    def __init__(self, products, sellers):
        self.products = {pid: (name, price, sid) for pid, name, price, sid in products}
        self.sellers = {sid: (name, min_amount) for sid, name, min_amount in sellers}
        self.orders = {}
        self.next_order_id = 1

    def place_order(self, customer_id, seller_id, lines):
        if seller_id not in self.sellers:
            raise ValueError("Seller does not exist")
        if not lines:
            raise ValueError("No items in order")
        if seller_id not in self.sellers:
            raise ValueError("Invalid seller ID")
        if not self._is_customer_authenticated(customer_id):
            raise ValueError("Customer is not authenticated")
        if not self._has_products_of_one_seller(lines):
            raise ValueError("Cart contains products from multiple sellers")

        total_amount = 0
        product_ids = set()
        for pid, quantity in lines:
            if pid not in self.products:
                raise ValueError("Product does not exist")
            _, price, sid = self.products[pid]
            if sid != seller_id:
                raise ValueError("Product belongs to a different seller")
            product_ids.add(pid)
            total_amount += price * quantity

        min_amount = self.sellers[seller_id][1]
        if total_amount < min_amount:
            raise ValueError(f"Order amount is less than the minimum required amount of {min_amount} kopiykas")

        order_id = self.next_order_id
        self.next_order_id += 1
        delivery_address = "Default delivery address"  # [SR-01]

        order = Order(order_id, customer_id, seller_id, lines, total_amount, delivery_address)
        self.orders[order_id] = order

        return order

    def _is_customer_authenticated(self, customer_id):
        # Placeholder for authentication logic
        return True

    def _has_products_of_one_seller(self, lines):
        seller_id = None
        for pid, _ in lines:
            _, _, sid = self.products[pid]
            if seller_id is None:
                seller_id = sid
            elif seller_id != sid:
                return False
        return True


def create_system(products, sellers):
    return OrderSystem(products, sellers)

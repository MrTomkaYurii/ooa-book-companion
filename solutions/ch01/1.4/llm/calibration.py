"""A correct implementation of the interface for calibrating checks.py (written by hand, not an LLM answer)."""


class System:
    def __init__(self, products, sellers):
        self.products = {t[0]: t for t in products}
        self.minimum = {s[0]: s[2] for s in sellers}

    def place_order(self, customer_id, seller_id, lines):
        if not lines or any(q <= 0 or t not in self.products or self.products[t][3] != seller_id for t, q in lines):
            raise ValueError("precondition")
        if sum(self.products[t][2] * q for t, q in lines) < self.minimum[seller_id]:
            raise ValueError("minimum amount")
        return {"lines": lines}


def create_system(products, sellers):
    return System(products, sellers)

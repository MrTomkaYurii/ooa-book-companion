"""Exercise 1.1-1. The actor version of the task of 1.1.4: the order, the discount rule and the delivery tariff are separate actors.

Every actor has its own message queue and private state; there is no shared state, the actors interact only
by messages. The result comes back through a future embedded in the message.
"""
import asyncio
import sys
from dataclasses import dataclass
from decimal import Decimal as D

sys.stdout.reconfigure(encoding="utf-8")


@dataclass(frozen=True)
class Calculate:            # message to the order actor
    items: tuple           # ((name, price, qty), ...)
    pickup: bool
    reply: asyncio.Future


@dataclass(frozen=True)
class ApplyDiscount:     # message to the discount actor
    total: D
    pickup: bool
    reply: asyncio.Future


@dataclass(frozen=True)
class AddDelivery:        # message to the delivery actor
    after_discount: D
    pickup: bool
    reply: asyncio.Future


class Actor:
    def __init__(self):
        self.mailbox = asyncio.Queue()

    async def run(self):
        while True:
            message = await self.mailbox.get()
            if message is None:
                return
            await self.handle(message)

    async def handle(self, message): ...


class DeliveryActor(Actor):
    def __init__(self, fee: D, threshold: D):
        super().__init__()
        self._fee, self._threshold = fee, threshold           # private state of the actor

    async def handle(self, m: AddDelivery):
        delivery = D("0") if m.pickup or m.after_discount >= self._threshold else self._fee
        m.reply.set_result(m.after_discount + delivery)


class DiscountActor(Actor):
    def __init__(self, threshold: D, share: D, delivery: DeliveryActor):
        super().__init__()
        self._threshold, self._share, self._delivery = threshold, share, delivery

    async def handle(self, m: ApplyDiscount):
        discount = (m.total * self._share).quantize(D("0.01")) if m.total >= self._threshold else D("0")
        await self._delivery.mailbox.put(AddDelivery(m.total - discount, m.pickup, m.reply))


class OrderActor(Actor):
    def __init__(self, discount: DiscountActor):
        super().__init__()
        self._discount = discount

    async def handle(self, m: Calculate):
        if any(q <= 0 for _, _, q in m.items):
            m.reply.set_exception(ValueError("Quantity must be positive"))
            return
        total = sum((D(price) * q for _, price, q in m.items), D("0"))
        await self._discount.mailbox.put(ApplyDiscount(total, m.pickup, m.reply))


DATA = [  # the same data as in run_all.py (1.1.4)
    ("1024", (("Borshch", "150", 2), ("Pampushky", "85", 1)), False),
    ("1025", (("Varenyky", "160", 3), ("Uzvar", "85", 2)), False),
    ("1026", (("Deruny", "120", 2),), True),
]


async def main():
    delivery = DeliveryActor(D("49"), D("500"))
    discount = DiscountActor(D("500"), D("0.10"), delivery)
    orders = OrderActor(discount)
    actors = [delivery, discount, orders]
    tasks = [asyncio.create_task(a.run()) for a in actors]
    loop = asyncio.get_running_loop()
    for number, items, pickup in DATA:
        reply = loop.create_future()
        await orders.mailbox.put(Calculate(items, pickup, reply))
        print(f"{number}: amount due {await reply} UAH")
    for a in actors:
        await a.mailbox.put(None)
    await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())

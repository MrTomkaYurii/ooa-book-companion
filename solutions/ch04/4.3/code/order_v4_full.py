"""Exercise 4.3-6, step 2. Adds what the acceptance criteria require: state and transition actions, and deferral."""
from order_v4 import S, InvalidTransition
from order_v4 import TRANSITIONS, Order as BaseOrder

ON_ENTRY = {S.CREATED: "reserveProducts", S.PAID: "notifyMerchant", S.PREPARING: "assignCourier",
            S.HANDED_TO_COURIER: "notifyCustomer", S.CANCELLED: "releaseReservation"}
ON_EXIT = {S.PREPARING: "releaseKitchen"}
EFFECTS = {(S.PAID, "cancel"): ("refundMoney",),
           (S.PREPARING, "cancel"): ("compensateMerchant",),
           (S.READY, "cancel"): ("compensateMerchant",)}
DEFERRED = {S.PREPARING: ("courierPickedUp",)}


class Order(BaseOrder):
    def __init__(self, number, perform=None):
        super().__init__(number)
        self.actions = []
        self._perform = perform or self.actions.append
        self._deferred = []

    def handle(self, event):
        if (self.status, event) not in TRANSITIONS:
            if event in DEFERRED.get(self.status, ()):
                self._deferred.append(event)
                return self.status
            raise InvalidTransition(f"{self.status.value} --{event}-->?")
        old_status = self.status
        if old_status in ON_EXIT:
            self._perform(ON_EXIT[old_status])
        for action in EFFECTS.get((old_status, event), ()):
            self._perform(action)
        super().handle(event)
        if self.status in ON_ENTRY:
            self._perform(ON_ENTRY[self.status])
        queue, self._deferred = self._deferred, []
        for deferred in queue:
            self.handle(deferred)
        return self.status

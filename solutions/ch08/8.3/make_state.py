"""Exercise 8.3-5. Builds delivery_state.py: design v2 with the State pattern moved in by hand.

  python solutions/ch08/8.3/make_state.py

The code of the states is written by hand (below); the script only inserts it into a copy of the book's delivery.py in
place of the transition block of class Order, so that the rest of the implementation is guaranteed to stay the same.
The attribute "status" becomes a property over the state object: checks and tests read it as before.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BOOK = (ROOT / "chapters/ch08/code/p82/delivery.py").read_text(encoding="utf-8")


def sub(text, old, new):
    assert text.count(old) == 1, old[:60]
    return text.replace(old, new)


STATES = '''# ------------------------------------------------------------------------------- states (the State pattern)
class OrderState:
    """The default behaviour is a refusal by the state precondition; the other preconditions are checked too,
    so that the exception names ALL false preconditions. A concrete state overrides only the allowed events."""

    status = None

    def check_payable(self, o):
        refuse_if([("R1_created", False), ("R2_online", o.online())])

    def register_payment(self, o, amount):
        refuse_if([("R1_created", False), ("R2_online", o.online()), ("R3_fullAmount", amount == o.total_value())])

    def check_awaiting_payment(self, o, reason):
        refuse_if([("R1_created", False), ("R2_reason", len(reason) > 0)])

    def cancel_on_timeout(self, o):
        refuse_if([("R1_created", False), ("R2_online", o.online())])

    def accept(self, o):
        refuse_if([("R1_canCook", False)])

    def assign_courier(self, o, courier):
        refuse_if([("R1_preparing", False), ("R2_notAssigned", o.delivery.courier is None),
                      ("R3_free", courier.free())])

    def check_assignment(self, o, courier, known):
        refuse_if([("P0_preparing", False), ("R1_notAssigned", o.delivery.courier is None),
                      ("R2_knownCourier", courier in known)])

    def mark_ready(self, o):
        refuse_if([("R1_preparing", False), ("R2_courierAssigned", o.delivery.courier is not None)])

    def hand_over(self, o, courier, code):
        refuse_if([("R1_ready", False), ("R2_ownCourier", o.delivery.courier is courier), ("R3_code", o.code == code)])

    def confirm_delivery(self, o, code):
        refuse_if([("R1_handedOver", False), ("R2_code", o.code == code)])

    def cancel(self, o):
        refuse_if([("R1_customerMayCancel", False)])

    def cancel_by_operator(self, o, reason):
        refuse_if([("R1_preparingOrReady", False), ("R2_reason", len(reason) > 0)])


class BeforeCookingState(OrderState):
    def cancel(self, o):
        o.status = Status.cancelled


class CreatedState(BeforeCookingState):
    def check_payable(self, o):
        refuse_if([("R2_online", o.online())])

    def register_payment(self, o, amount):
        refuse_if([("R2_online", o.online()), ("R3_fullAmount", amount == o.total_value())])
        o._add_payment(Kind.payment)
        o.status = Status.paid

    def check_awaiting_payment(self, o, reason):
        refuse_if([("R2_reason", len(reason) > 0)])

    def cancel_on_timeout(self, o):
        refuse_if([("R2_online", o.online())])
        o.status = Status.cancelled

    def accept(self, o):
        refuse_if([("R1_canCook", o.payment_method == PaymentMethod.cash)])
        o.status = Status.preparing


class PaidState(BeforeCookingState):
    def accept(self, o):
        o.status = Status.preparing

    def cancel(self, o):
        o._add_payment(Kind.refund)
        o.status = Status.cancelled


class ExecutionState(OrderState):
    def cancel_by_operator(self, o, reason):
        refuse_if([("R2_reason", len(reason) > 0)])
        if o.payments:
            o._add_payment(Kind.refund)
        o.delivery.release_courier()
        o.status = Status.cancelled


class PreparingState(ExecutionState):
    def assign_courier(self, o, courier):
        refuse_if([("R2_notAssigned", o.delivery.courier is None), ("R3_free", courier.free())])
        o.delivery.assign(courier)

    def check_assignment(self, o, courier, known):
        refuse_if([("R1_notAssigned", o.delivery.courier is None), ("R2_knownCourier", courier in known)])

    def mark_ready(self, o):
        refuse_if([("R2_courierAssigned", o.delivery.courier is not None)])
        o.status = Status.ready


class ReadyState(ExecutionState):
    def hand_over(self, o, courier, code):
        refuse_if([("R2_ownCourier", o.delivery.courier is courier), ("R3_code", o.code == code)])
        o.status = Status.handedToCourier


class HandedToCourierState(OrderState):
    def confirm_delivery(self, o, code):
        refuse_if([("R2_code", o.code == code)])
        o.delivery.complete(o.clock.now())
        if o.payment_method == PaymentMethod.cash:
            o._add_payment(Kind.payment)
        o.status = Status.delivered


class DeliveredState(OrderState):
    pass


class CancelledState(OrderState):
    pass


STATES_BY_STATUS = {Status.created: CreatedState(), Status.paid: PaidState(), Status.preparing: PreparingState(),
         Status.ready: ReadyState(), Status.handedToCourier: HandedToCourierState(),
         Status.delivered: DeliveredState(), Status.cancelled: CancelledState()}


class Order:'''

DELEGATES = '''    # --- transitions are delegated to the state object (the State pattern)
    @property
    def status(self):
        return self._state.status

    @status.setter
    def status(self, value):
        self._state = STATES_BY_STATUS[value]

''' + "".join(f"""    def {name}(self{args}):
        self._state.{name}(self{args})

""" for name, args in (("check_payable", ""), ("register_payment", ", amount"),
                       ("check_awaiting_payment", ", reason"), ("cancel_on_timeout", ""),
                       ("accept", ""), ("assign_courier", ", courier"),
                       ("check_assignment", ", courier, known"), ("mark_ready", ""),
                       ("hand_over", ", courier, code"), ("confirm_delivery", ", code"),
                       ("cancel", ""), ("cancel_by_operator", ", reason")))

NAMES = ["OrderState", "BeforeCookingState", "CreatedState", "PaidState", "ExecutionState", "PreparingState",
         "ReadyState", "HandedToCourierState", "DeliveredState", "CancelledState"]

text = sub(BOOK, "class Order:", STATES)
start = text.index("    # --- transitions of the state machine (section 6.3)")
end = text.index("@dataclass(eq=False)\nclass Customer:")
text = text[:start] + DELEGATES.rstrip() + "\n\n\n" + text[end:]
# every state knows its status
setup = "".join(f"{cls}.status = Status.{value}\n" for cls, value in (
    ("CreatedState", "created"), ("PaidState", "paid"), ("PreparingState", "preparing"),
    ("ReadyState", "ready"), ("HandedToCourierState", "handedToCourier"), ("DeliveredState", "delivered"),
    ("CancelledState", "cancelled")))
text = sub(text, "STATES_BY_STATUS = {", setup + "\n\nSTATES_BY_STATUS = {")
text = sub(text, '"""Section 8.2. A Python implementation',
           '"""Solution 8.3-5 (generated by make_state.py): the State pattern over the implementation of 8.2.\n\n'
           'Section 8.2. A Python implementation')
(HERE / "delivery_state.py").write_text(text, encoding="utf-8", newline="\n")
print(f"delivery_state.py: {len(text.splitlines())} lines against {len(BOOK.splitlines())}; state classes {len(NAMES)}")

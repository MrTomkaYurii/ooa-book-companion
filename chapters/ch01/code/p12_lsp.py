"""Section 1.2. Liskov substitution principle: a violation in the payment hierarchy and its removal."""
import sys
from abc import ABC, abstractmethod
from decimal import Decimal

sys.stdout.reconfigure(encoding="utf-8")


# ---------- Variant 1: "convenient" inheritance that breaks the contract ----------
class Payment(ABC):
    """Contract: refund(total) returns money to the customer if 0 < total <= paid."""

    def __init__(self, paid: Decimal):
        self.paid = paid
        self.refunded = Decimal("0")

    @abstractmethod
    def refund(self, total: Decimal) -> None: ...


class CardCharge(Payment):
    def refund(self, total):
        if not (0 < total <= self.paid - self.refunded):
            raise ValueError("Refund amount out of range")
        self.refunded += total                    # the request to the acquirer is omitted


class CashCharge(Payment):
    def refund(self, total):                    # strengthens the precondition to "false"
        raise NotImplementedError("The courier has already handed over the cash — no refund possible")


def cancel_paid(charge: Payment) -> str:
    """Client code written for the base type."""
    charge.refund(charge.paid)
    return f"refunded {charge.refunded}"


# ---------- Variant 2: a hierarchy by capabilities (interface segregation) ----------
class Payment(ABC):
    def __init__(self, paid: Decimal):
        self.paid = paid


class RefundableTrait(ABC):
    @abstractmethod
    def refund(self, total: Decimal) -> None: ...


class CardPayment(Payment, RefundableTrait):
    def __init__(self, paid):
        super().__init__(paid)
        self.refunded = Decimal("0")

    def refund(self, total):
        if not (0 < total <= self.paid - self.refunded):
            raise ValueError("Refund amount out of range")
        self.refunded += total


class CashPayment(Payment):
    pass                                          # does not promise a refund — and breaks nothing


def cancel(payment: Payment) -> str:
    if isinstance(payment, RefundableTrait):
        payment.refund(payment.paid)
        return f"refunded {payment.refunded}"
    return "a bonus-point compensation request has been created"   # a separate business process


if __name__ == "__main__":
    print("Variant 1:")
    for it in (CardCharge(Decimal("434.00")), CashCharge(Decimal("434.00"))):
        try:
            print(f"  {type(it).__name__}: {cancel_paid(it)}")
        except Exception as e:
            print(f"  {type(it).__name__}: FAILURE {type(e).__name__}: {e}")
    print("Variant 2:")
    for p in (CardPayment(Decimal("434.00")), CashPayment(Decimal("434.00"))):
        print(f"  {type(p).__name__}: {cancel(p)}")

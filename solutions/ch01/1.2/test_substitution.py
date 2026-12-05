"""Exercise 1.2-5. A substitution test for the payment hierarchy (variant 1 of p12_lsp.py).

One scenario is run for EVERY subclass of Payment and checks the contract of the base type:
  refund(total) with 0 < total <= paid − refunded increases refunded by total;
  an amount out of range raises ValueError.
Subclasses are found automatically, so a new subclass is checked without changing the test.

  python solutions/ch01/1.2/test_substitution.py
"""
import sys
import unittest
from decimal import Decimal

sys.path.insert(0, "chapters/ch01/code")
import p12_lsp  # noqa: E402

BASE = p12_lsp.CardCharge.__bases__[0]      # Payment of variant 1 (variant 2 reuses the name Payment)


def subclasses(base):
    for c in base.__subclasses__():
        yield c
        yield from subclasses(c)


class PaymentSubstitutionTest(unittest.TestCase):
    def test_refund_contract(self):
        for cls in subclasses(BASE):
            with self.subTest(subclass=cls.__name__):
                p = cls(Decimal("434.00"))
                p.refund(Decimal("100.00"))                       # a partial refund within range
                self.assertEqual(p.refunded, Decimal("100.00"))
                p.refund(Decimal("334.00"))                       # the rest
                self.assertEqual(p.refunded, Decimal("434.00"))
                with self.assertRaises(ValueError):                  # more than paid — ValueError
                    p.refund(Decimal("0.01"))


if __name__ == "__main__":
    unittest.main(verbosity=2)

"""Завдання 1.2-5. Тест підстановки для ієрархії платежів (рис. 1.7, а).

Один сценарій запускається для КОЖНОГО підкласу Платіж і перевіряє контракт базового типу:
  повернути(сума) при 0 < сума <= сплачено − повернено збільшує повернено на сума;
  сума поза межами — ValueError.
Підкласи знаходяться автоматично, тож новий підклас перевіряється без зміни тесту.

  python solutions/ch01/1.2/test_substitution.py
"""
import sys
import unittest
from decimal import Decimal

sys.path.insert(0, "chapters/ch01/code")
import p12_lsp  # noqa: E402


def підкласи(база):
    for к in база.__subclasses__():
        yield к
        yield from підкласи(к)


class ТестПідстановкиПлатежу(unittest.TestCase):
    def test_контракт_повернути(self):
        for клас in підкласи(p12_lsp.Платіж):
            with self.subTest(підклас=клас.__name__):
                п = клас(Decimal("434.00"))
                п.повернути(Decimal("100.00"))                       # часткове повернення в межах
                self.assertEqual(п.повернено, Decimal("100.00"))
                п.повернути(Decimal("334.00"))                       # решта
                self.assertEqual(п.повернено, Decimal("434.00"))
                with self.assertRaises(ValueError):                  # понад сплачене — ValueError
                    п.повернути(Decimal("0.01"))


if __name__ == "__main__":
    unittest.main(verbosity=2)

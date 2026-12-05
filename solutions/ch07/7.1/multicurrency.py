"""Exercise 7.1-4. Multiple currencies: extending the model and type checking the new constraints.

  python solutions/ch07/7.1/multicurrency.py

Creates domain_multi.ecore (a copy of the typed model with the data type ExchangeRate) and jobs_multi.txt
and checks them with the book's OclTypeCheck.java. ONLY the types are checked: the expressions were not
evaluated on objects.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "solutions/common"))
sys.stdout.reconfigure(encoding="utf-8")
from javarun import run  # noqa: E402

P71 = ROOT / "chapters/ch07/code/p71"
E = "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//"


def sub(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


model = (P71 / "domain_v5_typed.ecore").read_text(encoding="utf-8")
rate = ('  <eClassifiers xsi:type="ecore:EClass" name="ExchangeRate">\n' + "".join(
    f'    <eStructuralFeatures xsi:type="ecore:EAttribute" name="{n}" lowerBound="1" upperBound="1" eType="{E}{t}"/>\n'
    for n, t in (("fromCurrency", "EString"), ("toCurrency", "EString"), ("value", "EDouble"))) +
    '    <eStructuralFeatures xsi:type="ecore:EReference" name="asOf" lowerBound="1" upperBound="1" '
    'eType="#//DateTime" containment="true"/>\n  </eClassifiers>\n')
model = sub(model, '  <eClassifiers xsi:type="ecore:EClass" name="DateTime">',
            rate + '  <eClassifiers xsi:type="ecore:EClass" name="DateTime">')
AMOUNT = ('    <eStructuralFeatures xsi:type="ecore:EReference" name="amount" lowerBound="1" upperBound="1" '
          'eType="#//Money" containment="true"/>\n')
TIME = '    <eStructuralFeatures xsi:type="ecore:EReference" name="time"'
model = sub(model, AMOUNT + TIME, AMOUNT +
            '    <eStructuralFeatures xsi:type="ecore:EReference" name="rate" lowerBound="0" upperBound="1" '
            'eType="#//ExchangeRate" containment="true"/>\n' + TIME)
model = sub(model, '      <eParameters name="amount" upperBound="1" eType="' + E + 'EDouble"/>\n    </eOperations>\n'
                   '    <eOperations name="paymentDeclined">',
            '      <eParameters name="amount" upperBound="1" eType="#//Money"/>\n'
            '      <eParameters name="rate" upperBound="1" eType="#//ExchangeRate"/>\n    </eOperations>\n'
            '    <eOperations name="paymentDeclined">')
(HERE / "domain_multi.ecore").write_text(model, encoding="utf-8", newline="\n")

DEFS = """context Order def: totalValue : Real = self.items->collect(i | i.price.total * i.qty)->sum()
context Order def: orderCurrency : String = self.merchant.minOrder.currency
context Payment def: inOrderCurrency : Real = if self.rate.oclIsUndefined() then self.amount.total else (self.amount.total * self.rate.value * 100).round() / 100 endif
context Payment def: tolerance : Real = if self.rate.oclIsUndefined() then 0.001 else (0.005 * self.rate.value).max(0.01) endif"""
PAID = "self.payments->select(p | p.kind = PaymentKind::payment)"
BACK = "self.payments->select(p | p.kind = PaymentKind::refund)"
CONSTRAINTS = [
    ("B7_itemCurrency", "context Order\ninv B7_itemCurrency: self.items->forAll(i | i.price.currency = self.orderCurrency)"),
    ("B7_paymentRate", "context Payment\ninv B7_paymentRate: if self.amount.currency = self.order.orderCurrency then self.rate.oclIsUndefined() "
     "else not self.rate.oclIsUndefined() and self.rate.fromCurrency = self.amount.currency "
     "and self.rate.toCurrency = self.order.orderCurrency and self.rate.value > 0 endif"),
    ("P1_refundNotAbovePayment", f"context Order\ninv P1_refundNotAbovePayment: self.payments->collect(p | p.amount.currency)->asSet()->forAll(c | "
     f"{BACK}->select(p | p.amount.currency = c)->collect(p | p.amount.total)->sum() <= "
     f"{PAID}->select(p | p.amount.currency = c)->collect(p | p.amount.total)->sum())"),
    ("P2_cancelledWithoutCharge", f"context Order\ninv P2_cancelledWithoutCharge: self.status = OrderStatus::cancelled implies "
     f"self.payments->collect(p | p.amount.currency)->asSet()->forAll(c | "
     f"{BACK}->select(p | p.amount.currency = c)->collect(p | p.amount.total)->sum() = "
     f"{PAID}->select(p | p.amount.currency = c)->collect(p | p.amount.total)->sum())"),
    ("R3_fullAmount", "context System::paymentConfirmed(order : Order, amount : Money, rate : ExchangeRate) : OclVoid\n"
     "pre R3_fullAmount: if amount.currency = order.orderCurrency then sumOk else rateOk endif"
     .replace("sumOk", "amount.total = order.totalValue")
     .replace("rateOk", "((amount.total * rate.value * 100).round() / 100 - order.totalValue).abs() <= (0.005 * rate.value).max(0.01)")),
    ("Q3_amount / Q2_paidInFull", f"context Order\ninv Q3_amount: ({PAID}->collect(p | p.inOrderCurrency)->sum() - self.totalValue).abs() "
     f"<= {PAID}->collect(p | p.tolerance)->sum()"),
    ("Q2_refund", f"context Order\ninv Q2_refund: {PAID}->forAll(o | {BACK}->exists(p | p.amount.currency = o.amount.currency and p.amount.total = o.amount.total))"),
]
jobs = "\n====\n".join(f"# {name}\n{DEFS}\n{text}" for name, text in CONSTRAINTS)
(HERE / "jobs_multi.txt").write_text(jobs + "\n", encoding="utf-8", newline="\n")
code, out, err = run([P71 / "OclTypeCheck.java"], [HERE / "domain_multi.ecore", HERE / "jobs_multi.txt"])
print(out if not code else err)

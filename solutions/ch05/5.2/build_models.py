"""Exercises 5.2-1 and 5.2-2. Models derived from fig. 5.7 (chapters/ch05/figures/fig5_1_domain_model.puml)."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
src = (ROOT / "chapters/ch05/figures/fig5_1_domain_model.puml").read_text(encoding="utf-8")


def sub(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


m1 = sub(src, "  method : PaymentMethod\n}", "  method : PaymentMethod\n  kind : PaymentKind\n  result : PaymentResult\n}")
m1 = sub(m1, "enum PaymentMethod <<enumeration>> {", "enum PaymentKind <<enumeration>> {\n  payment\n  refund\n}\n"
         "enum PaymentResult <<enumeration>> {\n  pending\n  successful\n  declined\n}\n"
         "enum PaymentMethod <<enumeration>> {")
m1 = sub(m1, "Order \"1\" -- \"0..*\" Payment : is paid by >\n",
         "Order \"1\" -- \"0..*\" Payment : is paid by >\n")
(HERE / "domain_payment.puml").write_text(m1, encoding="utf-8", newline="\n")

m2 = sub(m1, "class Courier {", """class Review {
rating : Integer
text : String [0..1]
created : DateTime
}
class PromoCode {
code : String
discountPercent : Integer
validUntil : DateTime
usageLimit : Integer
}
class PromoApplication {
discountAmount : Money
}
class Courier {""")
m2 = sub(m2, "Delivery \"0..*\" -- \"0..1\" Courier : is performed by >\n",
         "Delivery \"0..*\" -- \"0..1\" Courier : is performed by >\n"
         "Customer \"1\" -- \"0..*\" Review : writes >\n"
         "Order \"1\" -- \"0..1\" Review : is rated by >\n"
         "Order \"1\" *-- \"0..1\" PromoApplication : takes into account >\n"
         "PromoApplication \"0..*\" -- \"1\" PromoCode : uses >\n")
(HERE / "domain_reviews.puml").write_text(m2, encoding="utf-8", newline="\n")

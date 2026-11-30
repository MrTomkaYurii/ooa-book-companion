"""Завдання 5.2-1 і 5.2-2. Похідні моделі від рис. 5.7 (chapters/ch05/figures/fig5_1_domain_model.puml)."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
src = (ROOT / "chapters/ch05/figures/fig5_1_domain_model.puml").read_text(encoding="utf-8")


def sub(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


m1 = sub(src, "  спосіб : СпосібОплати\n}", "  спосіб : СпосібОплати\n  вид : ВидПлатежу\n  результат : РезультатПлатежу\n}")
m1 = sub(m1, "enum СпосібОплати <<enumeration>> {", "enum ВидПлатежу <<enumeration>> {\n  оплата\n  повернення\n}\n"
         "enum РезультатПлатежу <<enumeration>> {\n  очікується\n  успішний\n  відхилений\n}\n"
         "enum СпосібОплати <<enumeration>> {")
m1 = sub(m1, "Замовлення \"1\" -- \"0..*\" Платіж : оплачується >\n",
         "Замовлення \"1\" -- \"0..*\" Платіж : оплачується >\n")
(HERE / "domain_payment.puml").write_text(m1, encoding="utf-8", newline="\n")

m2 = sub(m1, "class Курʼєр {", """class Відгук {
  оцінка : Integer
  текст : String [0..1]
  створено : ДатаЧас
}
class Промокод {
  код : String
  знижкаВідсотків : Integer
  дійснийДо : ДатаЧас
  лімітЗастосувань : Integer
}
class ЗастосуванняПромокоду {
  сумаЗнижки : Гроші
}
class Курʼєр {""")
m2 = sub(m2, "Доставка \"0..*\" -- \"0..1\" Курʼєр : виконується >\n",
         "Доставка \"0..*\" -- \"0..1\" Курʼєр : виконується >\n"
         "Клієнт \"1\" -- \"0..*\" Відгук : пише >\n"
         "Замовлення \"1\" -- \"0..1\" Відгук : оцінюється >\n"
         "Замовлення \"1\" *-- \"0..1\" ЗастосуванняПромокоду : враховує >\n"
         "ЗастосуванняПромокоду \"0..*\" -- \"1\" Промокод : використовує >\n")
(HERE / "domain_reviews.puml").write_text(m2, encoding="utf-8", newline="\n")

"""Завдання 7.1-4. Мультивалютність: розширення моделі й перевірка типів нових обмежень.

  python solutions/ch07/7.1/multicurrency.py

Створює domain_multi.ecore (копія типізованої моделі з типом даних КурсОбміну) і jobs_multi.txt
та перевіряє їх книжковим OclTypeCheck.java. Перевіряються ЛИШЕ типи: на обʼєктах вирази не обчислювалися.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "solutions/common"))
sys.stdout.reconfigure(encoding="utf-8")
from javarun import run  # noqa: E402

P71 = ROOT / "chapters/ch07/code/p71-uk"
E = "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//"


def sub(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


model = (P71 / "domain_v5_typed.ecore").read_text(encoding="utf-8")
rate = ('  <eClassifiers xsi:type="ecore:EClass" name="КурсОбміну">\n' + "".join(
    f'    <eStructuralFeatures xsi:type="ecore:EAttribute" name="{n}" lowerBound="1" upperBound="1" eType="{E}{t}"/>\n'
    for n, t in (("зВалюти", "EString"), ("уВалюту", "EString"), ("значення", "EDouble"))) +
    '    <eStructuralFeatures xsi:type="ecore:EReference" name="станомНа" lowerBound="1" upperBound="1" '
    'eType="#//ДатаЧас" containment="true"/>\n  </eClassifiers>\n')
model = sub(model, '  <eClassifiers xsi:type="ecore:EClass" name="ДатаЧас">',
            rate + '  <eClassifiers xsi:type="ecore:EClass" name="ДатаЧас">')
model = sub(model, '    <eStructuralFeatures xsi:type="ecore:EReference" name="сума" lowerBound="1" upperBound="1" '
                   'eType="#//Гроші" containment="true"/>\n    <eStructuralFeatures xsi:type="ecore:EReference" name="час"',
            '    <eStructuralFeatures xsi:type="ecore:EReference" name="сума" lowerBound="1" upperBound="1" '
            'eType="#//Гроші" containment="true"/>\n    <eStructuralFeatures xsi:type="ecore:EReference" name="курс" '
            'lowerBound="0" upperBound="1" eType="#//КурсОбміну" containment="true"/>\n'
            '    <eStructuralFeatures xsi:type="ecore:EReference" name="час"')
model = sub(model, '      <eParameters name="сума" upperBound="1" eType="' + E + 'EDouble"/>\n    </eOperations>\n'
                   '    <eOperations name="платіжВідхилено">',
            '      <eParameters name="сума" upperBound="1" eType="#//Гроші"/>\n'
            '      <eParameters name="курс" upperBound="1" eType="#//КурсОбміну"/>\n    </eOperations>\n'
            '    <eOperations name="платіжВідхилено">')
(HERE / "domain_multi.ecore").write_text(model, encoding="utf-8", newline="\n")

DEFS = """context Замовлення def: сумаЗначення : Real = self.позиції->collect(п | п.ціна.сума * п.кількість)->sum()
context Замовлення def: валютаЗамовлення : String = self.продавець.мінімальнаСума.валюта
context Платіж def: уВалютіЗамовлення : Real = if self.курс.oclIsUndefined() then self.сума.сума else (self.сума.сума * self.курс.значення * 100).round() / 100 endif
context Платіж def: допуск : Real = if self.курс.oclIsUndefined() then 0.001 else (0.005 * self.курс.значення).max(0.01) endif"""
PAID = "self.платежі->select(п | п.вид = ВидПлатежу::оплата)"
BACK = "self.платежі->select(п | п.вид = ВидПлатежу::повернення)"
CONSTRAINTS = [
    ("В7_валютаПозицій", "context Замовлення\ninv В7_валютаПозицій: self.позиції->forAll(п | п.ціна.валюта = self.валютаЗамовлення)"),
    ("В7_курсПлатежу", "context Платіж\ninv В7_курсПлатежу: if self.сума.валюта = self.замовлення.валютаЗамовлення then self.курс.oclIsUndefined() "
     "else not self.курс.oclIsUndefined() and self.курс.зВалюти = self.сума.валюта "
     "and self.курс.уВалюту = self.замовлення.валютаЗамовлення and self.курс.значення > 0 endif"),
    ("П1_поверненняНеБільшеОплати", f"context Замовлення\ninv П1_поверненняНеБільшеОплати: self.платежі->collect(п | п.сума.валюта)->asSet()->forAll(в | "
     f"{BACK}->select(п | п.сума.валюта = в)->collect(п | п.сума.сума)->sum() <= "
     f"{PAID}->select(п | п.сума.валюта = в)->collect(п | п.сума.сума)->sum())"),
    ("П2_скасованеБезСписання", f"context Замовлення\ninv П2_скасованеБезСписання: self.статус = СтатусЗамовлення::скасовано implies "
     f"self.платежі->collect(п | п.сума.валюта)->asSet()->forAll(в | "
     f"{BACK}->select(п | п.сума.валюта = в)->collect(п | п.сума.сума)->sum() = "
     f"{PAID}->select(п | п.сума.валюта = в)->collect(п | п.сума.сума)->sum())"),
    ("П3_повнаСума", "context Система::платіжПідтверджено(замовлення : Замовлення, сума : Гроші, курс : КурсОбміну) : OclVoid\n"
     "pre П3_повнаСума: if сума.валюта = замовлення.валютаЗамовлення then sumOk else rateOk endif"
     .replace("sumOk", "сума.сума = замовлення.сумаЗначення")
     .replace("rateOk", "((сума.сума * курс.значення * 100).round() / 100 - замовлення.сумаЗначення).abs() <= (0.005 * курс.значення).max(0.01)")),
    ("Q3_сума / Q2_оплаченоПовністю", f"context Замовлення\ninv Q3_сума: ({PAID}->collect(п | п.уВалютіЗамовлення)->sum() - self.сумаЗначення).abs() "
     f"<= {PAID}->collect(п | п.допуск)->sum()"),
    ("Q2_повернення", f"context Замовлення\ninv Q2_повернення: {PAID}->forAll(о | {BACK}->exists(п | п.сума.валюта = о.сума.валюта and п.сума.сума = о.сума.сума))"),
]
jobs = "\n====\n".join(f"# {name}\n{DEFS}\n{text}" for name, text in CONSTRAINTS)
(HERE / "jobs_multi.txt").write_text(jobs + "\n", encoding="utf-8", newline="\n")
code, out, err = run([P71 / "OclTypeCheck.java"], [HERE / "domain_multi.ecore", HERE / "jobs_multi.txt"])
print(out if not code else err)

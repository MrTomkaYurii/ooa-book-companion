"""Завдання 2.3-2. Сценарії перейменування на основі domain_v2.puml і порівняння model_diff ↔ model_diff_rename.

  python solutions/ch02/2.3/rename_cases/make_cases.py
"""
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ТУТ = Path(__file__).resolve().parent
КОРІНЬ = ТУТ.parents[3]
БАЗА = ТУТ.parent / "project/models/domain_v2.puml"
base = БАЗА.read_text(encoding="utf-8")

СЦЕНАРІЇ = {
    "A_явне_перейменування_атрибута": [
        ("  мінімальнаСума : Гроші\n", "  мінімальнаСумаЗамовлення : Гроші\n"),
        ("@startuml domain_v2\n", "@startuml domain_v2\n' @rename Продавець.мінімальнаСума -> Продавець.мінімальнаСумаЗамовлення\n")],
    "B_неанотоване_перейменування_атрибута": [
        ("  мінімальнаСума : Гроші\n", "  мінімальнаСумаЗамовлення : Гроші\n")],
    "C_видалення_й_додавання_різних_атрибутів": [
        ("  плановийЧас : ДатаЧас\n", "  дедлайн : ДатаЧас\n")],
    "D_перейменування_класу_без_анотації": [
        ("class Курʼєр {", "class Кур’єр {"), ("Курʼєр : виконується", "Кур’єр : виконується"),
        ("Курʼєр -[hidden]", "Кур’єр -[hidden]")],
    "G_перейменування_класу_з_анотацією": [
        ("class Курʼєр {", "class Кур’єр {"), ("Курʼєр : виконується", "Кур’єр : виконується"),
        ("Курʼєр -[hidden]", "Кур’єр -[hidden]"),
        ("@startuml domain_v2\n", "@startuml domain_v2\n' @rename Курʼєр -> Кур’єр\n")],
    "E_перейменування_зі_зміною_типу_без_анотації": [
        ("  мінімальнаСума : Гроші\n", "  мінімальнаСумаКопійки : Integer\n")],
    "F_перейменування_зі_зміною_типу_з_анотацією": [
        ("  мінімальнаСума : Гроші\n", "  мінімальнаСумаКопійки : Integer\n"),
        ("@startuml domain_v2\n", "@startuml domain_v2\n' @rename Продавець.мінімальнаСума -> Продавець.мінімальнаСумаКопійки\n")],
}

for назва, правки in СЦЕНАРІЇ.items():
    t = base
    for a, b in правки:
        assert a in t, (назва, a)
        t = t.replace(a, b, 1)
    f = ТУТ / f"{назва}.puml"
    f.write_text(t, encoding="utf-8")
    print(f"=== {назва}")
    for інструмент in ("tools/model_diff.py", "solutions/ch02/2.3/model_diff_rename.py"):
        r = subprocess.run([sys.executable, str(КОРІНЬ / інструмент), str(БАЗА), str(f)],
                           capture_output=True, text=True, encoding="utf-8")
        рядки = [x for x in r.stdout.splitlines()[1:] if x.strip()]
        print(f"  {Path(інструмент).name}:")
        for x in рядки:
            print("    " + x.strip())

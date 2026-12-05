"""Exercise 1.3-1. A fourth payment method, `Installment(payments)`, in the six implementations of p13.

Two variants of a copy of the source are built for every language:
  A — the new variant is declared and added to the closed hierarchy and the scenario, but the function `describe` is NOT changed;
  B — the complete change: a branch for the installment is added to `describe`.
Variant A shows whether the compiler (analyser) points at the place that needs a change, or what happens at run time.

  python solutions/ch01/1.3/installment.py            (from the repository root; the same tools as for run_all.py)
"""
import importlib.util
import shutil
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[3]
P13 = ROOT / "chapters/ch01/code/p13"
spec = importlib.util.spec_from_file_location("run_all", P13 / "run_all.py")
ra = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ra)

# (file, launcher from run_all, edits of variant A, the extra edit of variant B)
EDITS = {
    "Python": ("order.py", ra.python, [
        ("type Payment = Card | Cash | LoyaltyPoints",
         "@dataclass(frozen=True)\nclass Installment:\n    payments: int\n\n\n"
         "type Payment = Card | Cash | LoyaltyPoints | Installment"),
        ("(Card(\"**** 4242\"), Cash(), LoyaltyPoints(500))", "(Card(\"**** 4242\"), Cash(), LoyaltyPoints(500), Installment(3))"),
    ], ("        case LoyaltyPoints(qty):\n            return f\"{qty} points\"",
        "        case LoyaltyPoints(qty):\n            return f\"{qty} points\"\n"
        "        case Installment(n):\n            return f\"installment in {n} payments\"")),
    "Java": ("OrderDemo.java", ra.java, [
        ("permits Card, Cash, LoyaltyPoints {}", "permits Card, Cash, LoyaltyPoints, Installment {}\n"
                                                 "record Installment(int payments) implements Payment {}"),
        ("new LoyaltyPoints(500))", "new LoyaltyPoints(500), new Installment(3))"),
    ], ("case LoyaltyPoints b -> b.qty() + \" points\";",
        "case LoyaltyPoints b -> b.qty() + \" points\";\n"
        "            case Installment r -> \"installment in \" + r.payments() + \" payments\";")),
    "C#": ("order.cs", ra.csharp, [
        ("sealed record LoyaltyPoints(int Qty) : Payment;",
         "sealed record LoyaltyPoints(int Qty) : Payment;\nsealed record Installment(int Payments) : Payment;"),
        ("new LoyaltyPoints(500) }", "new LoyaltyPoints(500), new Installment(3) }"),
    ], ("LoyaltyPoints b => $\"{b.Qty} points\",",
        "LoyaltyPoints b => $\"{b.Qty} points\",\n        Installment r => $\"installment in {r.Payments} payments\",")),
    "TypeScript": ("order.ts", ra.typescript, [
        ("| { kind: \"points\"; qty: number };",
         "| { kind: \"points\"; qty: number }\n  | { kind: \"installment\"; payments: number };"),
        ("{ kind: \"points\", qty: 500 }]", "{ kind: \"points\", qty: 500 }, { kind: \"installment\", payments: 3 }]"),
    ], ("case \"points\": return `${payment.qty} points`;",
        "case \"points\": return `${payment.qty} points`;\n"
        "    case \"installment\": return `installment in ${payment.payments} payments`;")),
    "Kotlin": ("order.kt", ra.kotlin, [
        ("data class LoyaltyPoints(val qty: Int) : Payment",
         "data class LoyaltyPoints(val qty: Int) : Payment\ndata class Installment(val payments: Int) : Payment"),
        ("LoyaltyPoints(500)))", "LoyaltyPoints(500), Installment(3)))"),
    ], ("is LoyaltyPoints -> \"${payment.qty} points\"",
        "is LoyaltyPoints -> \"${payment.qty} points\"\n    is Installment -> \"installment in ${payment.payments} payments\"")),
    "Rust": ("order.rs", ra.rust, [
        ("    LoyaltyPoints { qty: u32 },\n}", "    LoyaltyPoints { qty: u32 },\n    Installment { payments: u32 },\n}"),
        ("Payment::LoyaltyPoints { qty: 500 }]", "Payment::LoyaltyPoints { qty: 500 }, Payment::Installment { payments: 3 }]"),
    ], ("Payment::LoyaltyPoints { qty } => format!(\"{qty} points\"),",
        "Payment::LoyaltyPoints { qty } => format!(\"{qty} points\"),\n"
        "            Payment::Installment { payments } => format!(\"installment in {payments} payments\"),")),
}


def apply(text, edits):
    for old, new in edits:
        if old not in text:
            raise SystemExit(f"fragment to edit not found: {old[:60]}")
        text = text.replace(old, new, 1)
    return text


def diagnostics(text: str) -> str:
    lines = [ln for ln in text.splitlines() if any(kw in ln.lower() for kw in
             ("error", "warning", "exhaust", "cs8509", "e0004", "non-exhaustive", "not covered",
              "does not cover", "must be exhaustive", "switch", "^^^", "is not assignable", "matchexception", "outofrange",
              "installment", "exception"))]
    return "\n      ".join(ln.strip()[:200] for ln in lines[:6]) or text.strip()[:300]


def trial(lang, variant):
    file, launch, edits_a, edit_b = EDITS[lang]
    folder = Path(tempfile.mkdtemp(prefix=f"p13_{'a' if variant == "A" else 'b'}_"))
    text = apply((P13 / file).read_text(encoding="utf-8"), edits_a + ([edit_b] if variant == "B" else []))
    (folder / file).write_text(text, encoding="utf-8")
    ra.HERE = folder
    try:
        output = launch()
        line = [ln for ln in output.splitlines() if "refund:" in ln][-1]
        return "compiles OK; runs OK", line.strip()
    except Exception as e:  # noqa: BLE001
        return "FAILED", diagnostics(str(e))
    finally:
        shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    for lang in EDITS:
        for variant in ("A", "B"):
            state, details = trial(lang, variant)
            print(f"{lang:<11} {variant}: {state}\n      {details}")

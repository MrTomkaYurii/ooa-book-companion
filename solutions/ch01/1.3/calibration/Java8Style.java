// A synthetic sample for calibrating checklist_13.py (NOT an LLM answer): typical mistakes M1, M3, M5, P1, M9.
import java.util.*;
class Money { public long minor; public String currency = "UAH"; Money(long m) { minor = m; } }
abstract class Payment {}
class Card extends Payment { String mask; }
class Cash extends Payment {}
class LoyaltyPoints extends Payment { int qty; }
class Order {
    public String number;
    private List<Object> items = new ArrayList<>();
    String describe(Payment payment) {
        switch (payment) {
            case Card k: return "card";
            default: return "other";
        }
    }
    void save() { try { Thread.sleep(1); } catch (InterruptedException e) {} }
}

// Section 1.3. A case-study fragment in Java 21 (record, sealed interface, pattern-matching switch).
import java.util.ArrayList;
import java.util.List;

record Money(long kopiykas, String currency) {             // data type: equals/hashCode by value
    static final Money ZERO = new Money(0, "UAH");
    static Money uah(long kopiykas) { return new Money(kopiykas, "UAH"); }

    Money plus(Money other) {
        if (!other.currency.equals(currency)) throw new IllegalArgumentException("different currencies");
        return new Money(kopiykas + other.kopiykas, currency);
    }
    Money minus(Money other) { return plus(new Money(-other.kopiykas, other.currency)); }
    Money multiply(int n) { return new Money(kopiykas * n, currency); }
    Money share(int percent) { return new Money(kopiykas * percent / 100, currency); }
    @Override public String toString() {
        return String.format("%d.%02d %s", kopiykas / 100, kopiykas % 100, currency);
    }
}

enum OrderStatus { DRAFT, PLACED, PAID }

interface DiscountRule { Money discount(Money total); }     // open hierarchy

record ThresholdDiscount(Money threshold, int percent) implements DiscountRule {
    public Money discount(Money total) {
        return total.kopiykas() >= threshold.kopiykas() ? total.share(percent) : Money.ZERO;
    }
}

final class NoDiscount implements DiscountRule {
    public Money discount(Money total) { return Money.ZERO; }
}

sealed interface Payment permits Card, Cash, LoyaltyPoints {}   // closed hierarchy
record Card(String mask) implements Payment {}
record Cash() implements Payment {}
record LoyaltyPoints(int qty) implements Payment {}

record Item(String name, Money price, int qty) {}

final class Order {
    private final String number;
    private final List<Item> items = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    Order(String number) { this.number = number; }

    void add(Item it) {
        if (status != OrderStatus.DRAFT) throw new IllegalStateException("the order has already been placed");
        items.add(it);
    }
    void place() {
        if (items.isEmpty()) throw new IllegalStateException("empty order");
        status = OrderStatus.PLACED;
    }
    Money total() {
        Money s = Money.ZERO;
        for (Item it : items) s = s.plus(it.price().multiply(it.qty()));
        return s;
    }
    Money amountDue(DiscountRule rule) {
        Money s = total();
        return s.minus(rule.discount(s));
    }
}

public class OrderDemo {
    static String describe(Payment payment) {
        return switch (payment) {                        // the compiler checks exhaustiveness
            case Card k -> "card " + k.mask();
            case Cash c -> "cash to the courier";
            case LoyaltyPoints b -> b.qty() + " points";
        };
    }
    static boolean canRefund(Payment payment) { return !(payment instanceof Cash); }
    static String yesNo(boolean b) { return b ? "yes" : "no"; }

    public static void main(String[] args) {
        var order = new Order("1024");
        order.add(new Item("Borshch", Money.uah(15000), 2));
        order.add(new Item("Pampushky", Money.uah(8500), 1));
        order.place();
        System.out.println("Total: " + order.total());
        System.out.println("Amount due (threshold discount): " + order.amountDue(new ThresholdDiscount(Money.uah(30000), 10)));
        System.out.println("Amount due (no discount): " + order.amountDue(new NoDiscount()));
        try {
            order.add(new Item("Uzvar", Money.uah(4000), 1));
            System.out.println("Change after placing: allowed");
        } catch (IllegalStateException e) {
            System.out.println("Change after placing: rejected");
        }
        for (Payment p : List.of(new Card("**** 4242"), new Cash(), new LoyaltyPoints(500)))
            System.out.println(describe(p) + " | refund: " + yesNo(canRefund(p)));
        System.out.println("Money equal by value: " + yesNo(Money.uah(100).equals(Money.uah(100))));
    }
}

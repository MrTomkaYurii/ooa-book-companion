import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

class Order {
    private final String number;
    private final OrderStatus status;
    private final List<Item> items = new ArrayList<>();

    public Order(String number) {
        this.number = number;
        this.status = OrderStatus.DRAFT;
    }

    public void add(Item it) {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Cannot add items after placing the order.");
        }
        items.add(it);
    }

    public void place() {
        status = OrderStatus.PLACED;
    }

    public Money total() {
        return items.stream()
                .map(Item::price)
                .reduce(Money.ZERO, Money::plus);
    }

    public Money amount_due(DiscountRule r) {
        return r.discount(total());
    }

    public String number() {
        return number;
    }

    public OrderStatus status() {
        return status;
    }

    public List<Item> items() {
        return List.copyOf(items);
    }
}

class Item {
    private final String name;
    private final Money price;
    private final int qty;

    public Item(String name, Money price, int qty) {
        this.name = name;
        this.price = price;
        this.qty = qty;
    }

    public String name() {
        return name;
    }

    public Money price() {
        return price;
    }

    public int qty() {
        return qty;
    }
}

interface DiscountRule {
    Money discount(Money total);
}

class ThresholdDiscount implements DiscountRule {
    private final Money threshold;
    private final int percent;

    public ThresholdDiscount(Money threshold, int percent) {
        this.threshold = threshold;
        this.percent = percent;
    }

    @Override
    public Money discount(Money total) {
        if (total.compareTo(threshold) >= 0) {
            return total.multiply(percent).share(100);
        }
        return Money.ZERO;
    }
}

class NoDiscount implements DiscountRule {
    @Override
    public Money discount(Money total) {
        return Money.ZERO;
    }
}

class Money {
    public static final Money ZERO = new Money(0, "UAH");

    private final int kopiykas;
    private final String currency;

    public Money(int kopiykas, String currency) {
        this.kopiykas = kopiykas;
        this.currency = currency;
    }

    public static Money of(int kopiykas) {
        return new Money(kopiykas, "UAH");
    }

    public static Money of(int kopiykas, String currency) {
        return new Money(kopiykas, currency);
    }

    public int kopiykas() {
        return kopiykas;
    }

    public String currency() {
        return currency;
    }

    public Money plus(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Cannot add different currencies");
        }
        return new Money(kopiykas + other.kopiykas, currency);
    }

    public Money minus(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Cannot subtract different currencies");
        }
        return new Money(kopiykas - other.kopiykas, currency);
    }

    public Money multiply(int n) {
        return new Money(kopiykas * n, currency);
    }

    public Money share(int percent) {
        return new Money(kopiykas * percent / 100, currency);
    }

    @Override
    public boolean equals(Object o) {
        if (this == o) return true;
        if (o == null || getClass() != o.getClass()) return false;
        Money money = (Money) o;
        return kopiykas == money.kopiykas && currency.equals(money.currency);
    }

    @Override
    public int hashCode() {
        return Objects.hash(kopiykas, currency);
    }
}

enum OrderStatus {
    DRAFT, PLACED, PAID
}

abstract class Payment {
    public abstract String describe();

    public abstract boolean canRefund();
}

class Card extends Payment {
    private final String mask;

    public Card(String mask) {
        this.mask = mask;
    }

    @Override
    public String describe() {
        return "Card: " + mask;
    }

    @Override
    public boolean canRefund() {
        return true;
    }
}

class Cash extends Payment {
    @Override
    public String describe() {
        return "Cash";
    }

    @Override
    public boolean canRefund() {
        return false;
    }
}

class LoyaltyPoints extends Payment {
    private final int qty;

    public LoyaltyPoints(int qty) {
        this.qty = qty;
    }

    @Override
    public String describe() {
        return "LoyaltyPoints: " + qty;
    }

    @Override
    public boolean canRefund() {
        return true;
    }
}

public class Main {
    public static void main(String[] args) {
        Order order = new Order("1024");

        Item borshch = new Item("Borshch", new Money(15000, "UAH"), 2);
        Item pampushky = new Item("Pampushky", new Money(8500, "UAH"), 1);

        order.add(borshch);
        order.add(pampushky);

        order.place();

        Money total = order.total();
        System.out.println("Total: " + total.kopiykas() + " UAH");

        DiscountRule thresholdDiscount = new ThresholdDiscount(new Money(30000, "UAH"), 10);
        Money amountWithDiscount = order.amount_due(thresholdDiscount);
        System.out.println("Amount due with 10% discount from 300.00: " + amountWithDiscount.kopiykas() + " UAH");

        DiscountRule noDiscount = new NoDiscount();
        Money amountNoDiscount = order.amount_due(noDiscount);
        System.out.println("Amount due without discount: " + amountNoDiscount.kopiykas() + " UAH");

        try {
            order.add(new Item("New Item", new Money(10000, "UAH"), 1));
        } catch (IllegalStateException e) {
            System.out.println("Cannot add items after placing the order: " + e.getMessage());
        }

        Payment card = new Card("****4242");
        Payment cash = new Cash();
        Payment loyaltyPoints = new LoyaltyPoints(500);

        System.out.println("Description of card: " + card.describe());
        System.out.println("Can refund card: " + card.canRefund());

        System.out.println("Description of cash: " + cash.describe());
        System.out.println("Can refund cash: " + cash.canRefund());

        System.out.println("Description of loyalty points: " + loyaltyPoints.describe());
        System.out.println("Can refund loyalty points: " + loyaltyPoints.canRefund());

        Money m1 = new Money(100, "UAH");
        Money m2 = new Money(100, "UAH");
        System.out.println("Money(100) == Money(100): " + m1.equals(m2));
    }
}

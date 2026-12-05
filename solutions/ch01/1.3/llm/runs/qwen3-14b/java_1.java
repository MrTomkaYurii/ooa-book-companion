import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

// Immutable Money type
class Money {
    private final int kopiykas;
    private final String currency = "UAH";

    public Money(int kopiykas) {
        this.kopiykas = kopiykas;
    }

    public int getKopiykas() {
        return kopiykas;
    }

    public String getCurrency() {
        return currency;
    }

    public Money plus(Money other) {
        if (!Objects.equals(this.currency, other.currency)) {
            throw new IllegalArgumentException("Cannot add different currencies");
        }
        return new Money(this.kopiykas + other.kopiykas);
    }

    public Money minus(Money other) {
        if (!Objects.equals(this.currency, other.currency)) {
            throw new IllegalArgumentException("Cannot subtract different currencies");
        }
        return new Money(this.kopiykas - other.kopiykas);
    }

    public Money multiply(int n) {
        return new Money(this.kopiykas * n);
    }

    public Money share(int percent) {
        return new Money((int) ((long) this.kopiykas * percent / 100));
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (obj == null || getClass() != obj.getClass()) return false;
        Money money = (Money) obj;
        return kopiykas == money.kopiykas && Objects.equals(currency, money.currency);
    }

    @Override
    public int hashCode() {
        return Objects.hash(kopiykas, currency);
    }

    @Override
    public String toString() {
        return String.format("%.2f %s", (double) kopiykas / 100, currency);
    }
}

// OrderStatus enumeration
enum OrderStatus {
    DRAFT, PLACED, PAID
}

// DiscountRule interface
interface DiscountRule {
    Money discount(Money total);
}

// ThresholdDiscount class
class ThresholdDiscount implements DiscountRule {
    private final Money threshold;
    private final int percent;

    public ThresholdDiscount(Money threshold, int percent) {
        this.threshold = threshold;
        this.percent = percent;
    }

    public Money discount(Money total) {
        if (total.compareTo(threshold) >= 0) {
            return total.multiply(percent).share(100);
        } else {
            return new Money(0);
        }
    }
}

// NoDiscount class
class NoDiscount implements DiscountRule {
    public Money discount(Money total) {
        return new Money(0);
    }
}

// Item class
class Item {
    private final String name;
    private final Money price;
    private final int qty;

    public Item(String name, Money price, int qty) {
        this.name = name;
        this.price = price;
        this.qty = qty;
    }

    public String getName() {
        return name;
    }

    public Money getPrice() {
        return price;
    }

    public int getQty() {
        return qty;
    }

    @Override
    public String toString() {
        return String.format("%s x %d @ %s", name, qty, price);
    }
}

// Order class
class Order {
    private final String number;
    private final OrderStatus status;
    private final List<Item> items = new ArrayList<>();
    private final List<DiscountRule> discountRules = new ArrayList<>();

    public Order(String number) {
        this.number = number;
        this.status = OrderStatus.DRAFT;
    }

    public void add(Item item) {
        if (status == OrderStatus.PLACED) {
            throw new IllegalStateException("Cannot add items after placing order");
        }
        items.add(item);
    }

    public void place() {
        status = OrderStatus.PLACED;
    }

    public Money total() {
        Money total = new Money(0);
        for (Item item : items) {
            total = total.plus(item.getPrice().multiply(item.getQty()));
        }
        return total;
    }

    public Money amountDue(DiscountRule rule) {
        Money total = total();
        Money discount = rule.discount(total);
        return total.minus(discount);
    }

    public String getNumber() {
        return number;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public List<Item> getItems() {
        return items;
    }

    public List<DiscountRule> getDiscountRules() {
        return discountRules;
    }
}

// Payment abstract class
abstract class Payment {
    public abstract String describe();

    public abstract boolean canRefund();
}

// Card class
class Card extends Payment {
    private final String mask;

    public Card(String mask) {
        this.mask = mask;
    }

    public String getMask() {
        return mask;
    }

    @Override
    public String describe() {
        return "Card ending with " + mask;
    }

    @Override
    public boolean canRefund() {
        return true;
    }
}

// Cash class
class Cash extends Payment {
    public Cash() {
    }

    @Override
    public String describe() {
        return "Cash";
    }

    @Override
    public boolean canRefund() {
        return false;
    }
}

// LoyaltyPoints class
class LoyaltyPoints extends Payment {
    private final int qty;

    public LoyaltyPoints(int qty) {
        this.qty = qty;
    }

    public int getQty() {
        return qty;
    }

    @Override
    public String describe() {
        return qty + " loyalty points";
    }

    @Override
    public boolean canRefund() {
        return false;
    }
}

// Main class
public class Main {
    public static void main(String[] args) {
        // Create items
        Money borshchPrice = new Money(15000); // 150.00
        Item borshch = new Item("Borshch", borshchPrice, 2);
        Money pampushkyPrice = new Money(8500); // 85.00
        Item pampushky = new Item("Pampushky", pampushkyPrice, 1);

        // Create order
        Order order = new Order("1024");
        order.add(borshch);
        order.add(pampushky);

        // Place order
        order.place();

        // Print total
        System.out.println("Total: " + order.total());

        // Create discount rules
        DiscountRule thresholdDiscount = new ThresholdDiscount(new Money(30000), 10); // 10% off from 300.00
        DiscountRule noDiscount = new NoDiscount();

        // Print amount due
        System.out.println("Amount due with 10% discount from 300.00: " + order.amountDue(thresholdDiscount));
        System.out.println("Amount due without discount: " + order.amountDue(noDiscount));

        // Try to add item after placing (should throw an exception)
        try {
            order.add(new Item("Extra", new Money(100), 1));
        } catch (IllegalStateException e) {
            System.out.println("Error: " + e.getMessage());
        }

        // Create payments
        Payment card = new Card("****4242");
        Payment cash = new Cash();
        Payment loyaltyPoints = new LoyaltyPoints(500);

        // Describe payments
        System.out.println("Card description: " + card.describe());
        System.out.println("Cash description: " + cash.describe());
        System.out.println("Loyalty points description: " + loyaltyPoints.describe());

        // Check refund possibility
        System.out.println("Card can refund: " + card.canRefund());
        System.out.println("Cash can refund: " + cash.canRefund());
        System.out.println("Loyalty points can refund: " + loyaltyPoints.canRefund());

        // Check equality of Money
        Money m1 = new Money(100);
        Money m2 = new Money(100);
        System.out.println("Money(100) == Money(100): " + m1.equals(m2));
    }
}

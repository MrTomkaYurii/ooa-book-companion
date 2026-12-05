import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class UMLModel {

    // DataType: Money
    public static class Money {
        private final int kopiykas;
        private final String currency = "UAH";

        public Money(int kopiykas) {
            this.kopiykas = kopiykas;
        }

        public static Money of(int kopiykas) {
            return new Money(kopiykas);
        }

        public int getKopiykas() {
            return kopiykas;
        }

        public String getCurrency() {
            return currency;
        }

        public Money plus(Money other) {
            if (!Objects.equals(this.currency, other.currency)) {
                throw new IllegalArgumentException("Cannot add Money with different currencies");
            }
            return new Money(this.kopiykas + other.kopiykas);
        }

        public Money minus(Money other) {
            if (!Objects.equals(this.currency, other.currency)) {
                throw new IllegalArgumentException("Cannot subtract Money with different currencies");
            }
            return new Money(this.kopiykas - other.kopiykas);
        }

        public Money multiply(int n) {
            return new Money(this.kopiykas * n);
        }

        public Money share(int percent) {
            return new Money((int) (this.kopiykas * (percent / 100.0)));
        }

        @Override
        public boolean equals(Object o) {
            if (this == o) return true;
            if (o == null || getClass() != o.getClass()) return false;
            Money money = (Money) o;
            return kopiykas == money.kopiykas && Objects.equals(currency, money.currency);
        }

        @Override
        public int hashCode() {
            return Objects.hash(kopiykas, currency);
        }

        @Override
        public String toString() {
            return currency + " " + (kopiykas / 100.0);
        }
    }

    // Enum: OrderStatus
    public enum OrderStatus {
        DRAFT, PLACED, PAID
    }

    // Interface: DiscountRule
    public interface DiscountRule {
        Money discount(Money total);
    }

    // Concrete Discount Rule: ThresholdDiscount
    public static class ThresholdDiscount implements DiscountRule {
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
            return Money.of(0);
        }
    }

    // Concrete Discount Rule: NoDiscount
    public static class NoDiscount implements DiscountRule {
        @Override
        public Money discount(Money total) {
            return Money.of(0);
        }
    }

    // DataType: Item
    public static class Item {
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

        public Money total() {
            return price.multiply(qty);
        }
    }

    // Class: Order
    public static class Order {
        private final String number;
        private final List<Item> items = new ArrayList<>();
        private OrderStatus status = OrderStatus.DRAFT;

        public Order(String number) {
            this.number = number;
        }

        public String getNumber() {
            return number;
        }

        public OrderStatus getStatus() {
            return status;
        }

        public void add(Item item) {
            if (status != OrderStatus.DRAFT) {
                throw new IllegalStateException("Cannot add items after placing the order");
            }
            items.add(item);
        }

        public void place() {
            if (status != OrderStatus.DRAFT) {
                throw new IllegalStateException("Order is already placed or paid");
            }
            status = OrderStatus.PLACED;
        }

        public Money total() {
            Money sum = Money.of(0);
            for (Item item : items) {
                sum = sum.plus(item.total());
            }
            return sum;
        }

        public Money amount_due(DiscountRule rule) {
            return total().minus(rule.discount(total()));
        }

        public List<Item> getItems() {
            return items;
        }
    }

    // Abstract Class: Payment
    public abstract static class Payment {
        public abstract String describe();
        public abstract boolean canRefund();
    }

    // Concrete Payment: Card
    public static class Card extends Payment {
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

    // Concrete Payment: Cash
    public static class Cash extends Payment {
        @Override
        public String describe() {
            return "Cash";
        }

        @Override
        public boolean canRefund() {
            return false;
        }
    }

    // Concrete Payment: LoyaltyPoints
    public static class LoyaltyPoints extends Payment {
        private final int qty;

        public LoyaltyPoints(int qty) {
            this.qty = qty;
        }

        @Override
        public String describe() {
            return "Loyalty Points: " + qty;
        }

        @Override
        public boolean canRefund() {
            return true;
        }
    }

    // Main
    public static void main(String[] args) {
        // Create items
        Item borshch = new Item("Borshch", Money.of(15000), 2); // 150.00 UAH x 2
        Item pampushky = new Item("Pampushky", Money.of(8500), 1); // 85.00 UAH x 1

        // Create order
        Order order = new Order("1024");
        order.add(borshch);
        order.add(pampushky);
        order.place();

        // Print total
        System.out.println("Total: " + order.total());

        // Apply discount rules
        DiscountRule tenPercentDiscount = new ThresholdDiscount(Money.of(30000), 10); // 10% from 300.00
        DiscountRule noDiscount = new NoDiscount();

        System.out.println("Amount due with 10% discount from 300.00: " + order.amount_due(tenPercentDiscount));
        System.out.println("Amount due without discount: " + order.amount_due(noDiscount));

        // Try to add item after placing
        try {
            order.add(new Item("Test", Money.of(1000), 1));
        } catch (IllegalStateException e) {
            System.out.println("Error: " + e.getMessage());
        }

        // Describe and refund check for payments
        Payment card = new Card("****4242");
        Payment cash = new Cash();
        Payment loyaltyPoints = new LoyaltyPoints(500);

        System.out.println("Description of card: " + card.describe());
        System.out.println("Can refund card: " + card.canRefund());
        System.out.println("Description of cash: " + cash.describe());
        System.out.println("Can refund cash: " + cash.canRefund());
        System.out.println("Description of loyalty points: " + loyaltyPoints.describe());
        System.out.println("Can refund loyalty points: " + loyaltyPoints.canRefund());

        // Check equality of Money
        System.out.println("Money(100) == Money(100): " + (Money.of(100).equals(Money.of(100))));
    }
}

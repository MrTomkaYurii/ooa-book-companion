import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class UMLModel {

    // DataType: Money
    public static class Money {
        private final int kopiykas;
        private final String currency = "UAH";

        public Money(double value) {
            this.kopiykas = (int) (value * 100);
        }

        public int getKopiykas() {
            return kopiykas;
        }

        public String getCurrency() {
            return currency;
        }

        public Money plus(Money other) {
            return new Money((this.kopiykas + other.kopiykas) / 100.0);
        }

        public Money minus(Money other) {
            return new Money((this.kopiykas - other.kopiykas) / 100.0);
        }

        public Money multiply(int n) {
            return new Money((this.kopiykas * n) / 100.0);
        }

        public Money share(int percent) {
            return new Money((this.kopiykas * percent) / 100.0 / 100.0);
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
            return String.format("%.2f %s", kopiykas / 100.0, currency);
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

        @Override
        public String toString() {
            return String.format("%s: %.2f x %d", name, price.kopiykas / 100.0, qty);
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

    // Class: ThresholdDiscount
    public static class ThresholdDiscount implements DiscountRule {
        private final Money threshold;
        private final int percent;

        public ThresholdDiscount(Money threshold, int percent) {
            this.threshold = threshold;
            this.percent = percent;
        }

        @Override
        public Money discount(Money total) {
            if (total.kopiykas >= threshold.kopiykas) {
                return total.multiply(100 - percent).multiply(1).divide(100);
            }
            return total;
        }
    }

    // Class: NoDiscount
    public static class NoDiscount implements DiscountRule {
        @Override
        public Money discount(Money total) {
            return total;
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

        public void add(Item item) {
            if (status != OrderStatus.DRAFT) {
                throw new IllegalStateException("Cannot add item after placing the order.");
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

        public Money amountDue(DiscountRule discountRule) {
            return total().minus(discountRule.discount(total()));
        }

        public String getNumber() {
            return number;
        }

        public OrderStatus getStatus() {
            return status;
        }
    }

    // Abstract Class: Payment
    public abstract static class Payment {
        public abstract String describe();
        public abstract boolean canRefund();
    }

    // Class: Card
    public static class Card extends Payment {
        private final String mask;

        public Card(String mask) {
            this.mask = mask;
        }

        @Override
        public String describe() {
            return "Card: ****" + mask;
        }

        @Override
        public boolean canRefund() {
            return true;
        }
    }

    // Class: Cash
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

    // Class: LoyaltyPoints
    public static class LoyaltyPoints extends Payment {
        private final int qty;

        public LoyaltyPoints(int qty) {
            this.qty = qty;
        }

        @Override
        public String describe() {
            return String.format("LoyaltyPoints: %d points", qty);
        }

        @Override
        public boolean canRefund() {
            return true;
        }
    }

    public static void main(String[] args) {
        // Create order
        Order order = new Order("1024");

        // Add items
        Item borshch = new Item("Borshch", new Money(150.00), 2);
        Item pampushky = new Item("Pampushky", new Money(85.00), 1);

        order.add(borshch);
        order.add(pampushky);

        // Place the order
        order.place();

        // Print total
        System.out.println("Total: " + order.total());

        // Apply discount
        DiscountRule discountRule = new ThresholdDiscount(new Money(300.00), 10);
        System.out.println("Amount due with 10% discount from 300.00: " + order.amountDue(discountRule));
        System.out.println("Amount due without discount: " + order.amountDue(new NoDiscount()));

        // Try to add item after placing (should throw an error)
        try {
            order.add(new Item("Varenyky", new Money(50.00), 1));
        } catch (IllegalStateException e) {
            System.out.println("Error: " + e.getMessage());
        }

        // Describe and check refund for different payment types
        Payment card = new Card("4242");
        Payment cash = new Cash();
        Payment loyaltyPoints = new LoyaltyPoints(500);

        System.out.println("Card: " + card.describe() + ", Refund: " + card.canRefund());
        System.out.println("Cash: " + cash.describe() + ", Refund: " + cash.canRefund());
        System.out.println("LoyaltyPoints: " + loyaltyPoints.describe() + ", Refund: " + loyaltyPoints.canRefund());

        // Check equality of Money objects
        Money money1 = new Money(100.00);
        Money money2 = new Money(100.00);
        System.out.println("Money(100) == Money(100): " + money1.equals(money2));
    }
}

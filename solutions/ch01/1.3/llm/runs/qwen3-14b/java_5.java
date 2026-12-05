import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class UMLModelImplementation {

    enum OrderStatus {
        DRAFT, PLACED, PAID
    }

    interface DiscountRule {
        Money discount(Money total);
    }

    record Money(int kopiykas, String currency) {
        public static final String DEFAULT_CURRENCY = "UAH";

        public Money {
            if (currency == null) {
                currency = DEFAULT_CURRENCY;
            }
        }

        public Money plus(Money other) {
            if (!Objects.equals(currency, other.currency)) {
                throw new IllegalArgumentException("Cannot add different currencies");
            }
            return new Money(kopiykas + other.kopiykas, currency);
        }

        public Money minus(Money other) {
            if (!Objects.equals(currency, other.currency)) {
                throw new IllegalArgumentException("Cannot subtract different currencies");
            }
            return new Money(kopiykas - other.kopiykas, currency);
        }

        public Money multiply(int n) {
            return new Money(kopiykas * n, currency);
        }

        public Money share(int percent) {
            if (percent <= 0 || percent > 100) {
                throw new IllegalArgumentException("Percent must be between 1 and 100");
            }
            return new Money((int) (kopiykas * percent / 100.0), currency);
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

    record Item(String name, Money price, int qty) {
        public Money total() {
            return price.multiply(qty);
        }
    }

    class Order {
        private final String number;
        private final OrderStatus status;
        private final List<Item> items = new ArrayList<>();

        public Order(String number) {
            this.number = number;
            this.status = OrderStatus.DRAFT;
        }

        public void add(Item item) {
            if (status == OrderStatus.PLACED) {
                throw new IllegalStateException("Cannot add item to placed order");
            }
            items.add(item);
        }

        public void place() {
            if (status != OrderStatus.DRAFT) {
                throw new IllegalStateException("Order is not in draft state");
            }
            status = OrderStatus.PLACED;
        }

        public Money total() {
            Money total = Money.of(0, "UAH");
            for (Item item : items) {
                total = total.plus(item.total());
            }
            return total;
        }

        public Money amountDue(DiscountRule discountRule) {
            if (status != OrderStatus.PLACED) {
                throw new IllegalStateException("Order is not placed");
            }
            return total().minus(discountRule.discount(total()));
        }

        public String toString() {
            return "Order " + number + ", status: " + status + ", items: " + items.size();
        }
    }

    static class ThresholdDiscount implements DiscountRule {
        private final Money threshold;
        private final int percent;

        public ThresholdDiscount(Money threshold, int percent) {
            this.threshold = threshold;
            this.percent = percent;
        }

        @Override
        public Money discount(Money total) {
            if (total.compareTo(threshold) >= 0) {
                return total.share(percent);
            }
            return Money.of(0, "UAH");
        }
    }

    static class NoDiscount implements DiscountRule {
        @Override
        public Money discount(Money total) {
            return Money.of(0, "UAH");
        }
    }

    abstract class Payment {
        public abstract String describe();

        public abstract boolean canRefund();
    }

    static class Card extends Payment {
        private final String mask;

        public Card(String mask) {
            this.mask = mask;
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

    static class Cash extends Payment {
        @Override
        public String describe() {
            return "Cash";
        }

        @Override
        public boolean canRefund() {
            return false;
        }
    }

    static class LoyaltyPoints extends Payment {
        private final int qty;

        public LoyaltyPoints(int qty) {
            this.qty = qty;
        }

        @Override
        public String describe() {
            return qty + " loyalty points";
        }

        @Override
        public boolean canRefund() {
            return true;
        }
    }

    public static void main(String[] args) {
        Money hundred = new Money(100, "UAH");
        Money hundred2 = new Money(100, "UAH");
        System.out.println("Money equality: " + hundred.equals(hundred2));

        Item borshch = new Item("Borshch", new Money(15000, "UAH"), 2);
        Item pampushky = new Item("Pampushky", new Money(8500, "UAH"), 1);

        Order order = new Order("1024");
        order.add(borshch);
        order.add(pampushky);
        order.place();

        System.out.println("Total: " + order.total());

        DiscountRule tenPercentDiscount = new ThresholdDiscount(new Money(30000, "UAH"), 10);
        System.out.println("Amount due with discount: " + order.amountDue(tenPercentDiscount));
        System.out.println("Amount due without discount: " + order.amountDue(new NoDiscount()));

        try {
            order.add(borshch);
        } catch (IllegalStateException e) {
            System.out.println("Error: " + e.getMessage());
        }

        Payment card = new Card("****4242");
        Payment cash = new Cash();
        Payment points = new LoyaltyPoints(500);

        System.out.println("Card description: " + card.describe());
        System.out.println("Card can refund: " + card.canRefund());
        System.out.println("Cash description: " + cash.describe());
        System.out.println("Cash can refund: " + cash.canRefund());
        System.out.println("Loyalty points description: " + points.describe());
        System.out.println("Loyalty points can refund: " + points.canRefund());
    }
}

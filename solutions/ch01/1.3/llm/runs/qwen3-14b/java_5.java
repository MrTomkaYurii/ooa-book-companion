import java.math.BigDecimal;
import java.math.RoundingMode;

public class UMLModelImplementation {

    // <<dataType>> Гроші
    public static class Гроші {
        private final int копійки;
        private final String валюта = "UAH";

        public Гроші(double value) {
            this( (int)(value * 100) );
        }

        public Гроші(int копійки) {
            this.копійки = копійки;
        }

        public static Гроші of(double value) {
            return new Гроші(value);
        }

        public Гроші плюс(Гроші інші) {
            return new Гроші( this.копійки + інші.копійки );
        }

        public Гроші мінус(Гроші інші) {
            return new Гроші( this.копійки - інші.копійки );
        }

        public Гроші помножити(int n) {
            return new Гроші( this.копійки * n );
        }

        public Гроші частка(int відсотки) {
            return new Гроші( (int)( (this.копійки * відсотки) / 100.0 ) );
        }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) return true;
            if (!(obj instanceof Гроші)) return false;
            return this.копійки == ((Гроші) obj).копійки;
        }

        @Override
        public int hashCode() {
            return Integer.hashCode(копійки);
        }

        @Override
        public String toString() {
            int гривні = копійки / 100;
            int коп = копійки % 100;
            return String.format("%d.%02d %s", гривні, коп, валюта);
        }
    }

    // Enum СтатусЗамовлення
    public enum СтатусЗамовлення {
        ЧЕРНЕТКА,
        ОФОРМЛЕНО,
        ОПЛАЧЕНО
    }

    // Interface ПравилоЗнижки
    public interface ПравилоЗнижки {
        Гроші знижка(Гроші сума);
    }

    // Class ЗнижкаВідСуми
    public class ЗнижкаВідСуми implements ПравилоЗнижки {
        private final Гроші поріг;
        private final int відсотки;

        public ЗнижкаВідСуми(Гроші поріг, int відсотки) {
            this.поріг = поріг;
            this.відсотки = відсотки;
        }

        @Override
        public Гроші знижка(Гроші сума) {
            if (сума.копійки >= поріг.копійки) {
                return сума.частка(відсотки);
            }
            return Гроші.of(0);
        }
    }

    // Class БезЗнижки
    public class БезЗнижки implements ПравилоЗнижки {
        @Override
        public Гроші знижка(Гроші сума) {
            return Гроші.of(0);
        }
    }

    // <<dataType>> Позиція
    public static class Позиція {
        private final String назва;
        private final Гроші ціна;
        private final int кількість;

        public Позиція(String назва, Гроші ціна, int кількість) {
            this.назва = назва;
            this.ціна = ціна;
            this.кількість = кількість;
        }

        public Гроші сума() {
            return ціна.помножити(кількість);
        }

        public String toString() {
            return String.format("%s, %s × %d", назва, ціна, кількість);
        }
    }

    // Class Замовлення
    public class Замовлення {
        private final String номер;
        private final СтатусЗамовлення статус = СтатусЗамовлення.ЧЕРНЕТКА;
        private final java.util.List<Позиція> позиції = new java.util.ArrayList<>();
        private ПравилоЗнижки правило;

        public Замовлення(String номер) {
            this.номер = номер;
        }

        public void додати(Позиція п) {
            if (статус != СтатусЗамовлення.ЧЕРНЕТКА) {
                throw new IllegalStateException("Замовлення вже оформлено");
            }
            позиції.add(п);
        }

        public void оформити() {
            this.статус = СтатусЗамовлення.ОФОРМЛЕНО;
        }

        public Гроші сума() {
            Гроші total = Гроші.of(0);
            for (Позиція п : позиції) {
                total = total.плюс(п.сума());
            }
            return total;
        }

        public Гроші до_сплати(ПравилоЗнижки пр) {
            this.правило = пр;
            Гроші сума = сума();
            return сума.мінус(пр.знижка(сума));
        }

        public String toString() {
            return String.format("Замовлення №%s", номер);
        }
    }

    // Abstract class Оплата
    public abstract class Оплата {
        public abstract String опис();

        public abstract boolean можна_повернути();
    }

    // Class Картка
    public class Картка extends Оплата {
        private final String маска;

        public Картка(String маска) {
            this.маска = маска;
        }

        @Override
        public String опис() {
            return String.format("Картка %s", маска);
        }

        @Override
        public boolean можна_повернути() {
            return true;
        }
    }

    // Class Готівка
    public class Готівка extends Оплата {
        @Override
        public String опис() {
            return "Готівка";
        }

        @Override
        public boolean можна_повернути() {
            return false;
        }
    }

    // Class Бонуси
    public class Бонуси extends Оплата {
        private final int кількість;

        public Бонуси(int кількість) {
            this.кількість = кількість;
        }

        @Override
        public String опис() {
            return String.format("%d бонусів", кількість);
        }

        @Override
        public boolean можна_повернути() {
            return true;
        }
    }

    // Main
    public static void main(String[] args) {
        // Створення позицій
        Позиція борщ = new Позиція("Борщ", Гроші.of(150.00), 2);
        Позиція пампушки = new Позиція("Пампушки", Гроші.of(85.00), 1);

        // Створення замовлення
        Замовлення замовлення = new Замовлення("1024");
        замовлення.додати(борщ);
        замовлення.додати(пампушки);
        замовлення.оформити();

        // Виведення суми
        System.out.println("Сума замовлення: " + замовлення.сума());

        // Знижки
        ПравилоЗнижки знижка10 = new ЗнижкаВідСуми(Гроші.of(300.00), 10);
        ПравилоЗнижки безЗнижки = new БезЗнижки();

        System.out.println("До сплати зі знижкою 10% від 300.00: " + замовлення.до_сплати(знижка10));
        System.out.println("До сплати без знижки: " + замовлення.до_сплати(безЗнижки));

        // Спроба додати позицію після оформлення
        try {
            замовлення.додати(new Позиція("Торт", Гроші.of(500.00), 1));
        } catch (IllegalStateException e) {
            System.out.println("Помилка: " + e.getMessage());
        }

        // Опис і можливість повернення оплат
        Оплата картка = new Картка("**** 4242");
        Оплата готівка = new Готівка();
        Оплата бонуси = new Бонуси(500);

        System.out.println("Опис картки: " + картка.опис() + ", можна повернути: " + картка.можна_повернути());
        System.out.println("Опис готівки: " + готівка.опис() + ", можна повернути: " + готівка.можна_повернути());
        System.out.println("Опис бонусів: " + бонуси.опис() + ", можна повернути: " + бонуси.можна_повернути());

        // Перевірка рівності Гроші
        Гроші money1 = Гроші.of(100);
        Гроші money2 = Гроші.of(100);
        System.out.println("Гроші(100) == Гроші(100): " + (money1.equals(money2)));
    }
}

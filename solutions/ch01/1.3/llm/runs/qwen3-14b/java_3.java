import java.math.BigDecimal;
import java.math.RoundingMode;

class Замовлення {
    private String номер;
    private СтатусЗамовлення статус;
    private java.util.List<Позиція> позиції = new java.util.ArrayList<>();

    public Замовлення(String номер) {
        this.номер = номер;
        this.статус = СтатусЗамовлення.ЧЕРНЕТКА;
    }

    public void додати(Позиція п) {
        if (статус != СтатусЗамовлення.ЧЕРНЕТКА) {
            throw new IllegalStateException("Додавання позицій можливе лише в чернетці.");
        }
        позиції.add(п);
    }

    public void оформленити() {
        if (статус == СтатусЗамовлення.ОФОРМЛЕНО) {
            throw new IllegalStateException("Замовлення вже оформлено.");
        }
        статус = СтатусЗамовлення.ОФОРМЛЕНО;
    }

    public Гроші сума() {
        Гроші total = new Гроші("UAH", 0);
        for (Позиція п : позиції) {
            total = total.плюс(п.ціна().помножити(п.кількість()));
        }
        return total;
    }

    public Гроші до_сплати(ПравилоЗнижки пр) {
        Гроші сума = сума();
        return пр.знижка(сума);
    }

    public String toString() {
        return "Замовлення №" + номер + ", статус: " + статус + ", кількість позицій: " + позиції.size();
    }
}

class Позиція {
    private String назва;
    private Гроші ціна;
    private Integer кількість;

    public Позиція(String назва, Гроші ціна, Integer кількість) {
        this.назва = назва;
        this.ціна = ціна;
        this.кількість = кількість;
    }

    public String назва() {
        return назва;
    }

    public Гроші ціна() {
        return ціна;
    }

    public Integer кількість() {
        return кількість;
    }
}

interface ПравилоЗнижки {
    Гроші знижка(Гроші сума);
}

class ЗнижкаВідСуми implements ПравилоЗнижки {
    private Гроші поріг;
    private Integer відсотки;

    public ЗнижкаВідСуми(Гроші поріг, Integer відсотки) {
        this.поріг = поріг;
        this.відсотки = відсотки;
    }

    public Гроші знижка(Гроші сума) {
        if (suma.копійки() >= поріг.копійки()) {
            return сума.частка(відсотки);
        }
        return new Гроші(сума.валюта(), 0);
    }
}

class БезЗнижки implements ПравилоЗнижки {
    public Гроші знижка(Гроші сума) {
        return new Гроші(сума.валюта(), 0);
    }
}

class Гроші {
    private Integer копійки;
    private String валюта;

    public Гроші(String валюта, Integer копійки) {
        this.валюта = валюта;
        this.копійки = копійки;
    }

    public static Гроші valueOf(String валюта, double value) {
        BigDecimal total = BigDecimal.valueOf(value * 100).setScale(0, RoundingMode.HALF_UP);
        return new Гроші(валюта, total.intValue());
    }

    public Integer копійки() {
        return копійки;
    }

    public String валюта() {
        return валюта;
    }

    public Гроші плюс(Гроші інші) {
        if (!this.валюта.equals(інші.валюта)) {
            throw new IllegalArgumentException("Різні валюти: " + this.валюта + " vs " + інші.валюта);
        }
        return new Гроші(валюта, копійки + інші.копійки());
    }

    public Гроші мінус(Гроші інші) {
        if (!this.валюта.equals(інші.валюта)) {
            throw new IllegalArgumentException("Різні валюти: " + this.валюта + " vs " + інші.валюта);
        }
        return new Гроші(валюта, копійки - інші.копійки());
    }

    public Гроші помножити(Integer n) {
        return new Гроші(валюта, копійки * n);
    }

    public Гроші частка(Integer відсотки) {
        BigDecimal percent = BigDecimal.valueOf(відсотки).divide(BigDecimal.valueOf(100));
        BigDecimal value = BigDecimal.valueOf(копійки).multiply(percent).setScale(0, RoundingMode.HALF_UP);
        return new Гроші(валюта, value.intValue());
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (!(obj instanceof Гроші)) return false;
        Гроші other = (Гроші) obj;
        return this.валюта.equals(other.валюта) && this.копійки.equals(other.копійки);
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(валюта, копійки);
    }

    @Override
    public String toString() {
        return валюта + " " + (kopійки / 100.0);
    }
}

enum СтатусЗамовлення {
    ЧЕРНЕТКА,
    ОФОРМЛЕНО,
    ОПЛАЧЕНО
}

abstract class Оплата {
    public abstract String опис();
    public abstract boolean можна_повернути();
}

class Картка extends Оплата {
    private String маска;

    public Картка(String маска) {
        this.маска = маска;
    }

    public String опис() {
        return "Оплата карткою: " + маска;
    }

    public boolean можна_повернути() {
        return true;
    }
}

class Готівка extends Оплата {
    public String опис() {
        return "Оплата готівкою";
    }

    public boolean можна_повернути() {
        return false;
    }
}

class Бонуси extends Оплата {
    private Integer кількість;

    public Бонуси(Integer кількість) {
        this.кількість = кількість;
    }

    public String опис() {
        return "Оплата бонусами: " + кількість + " бонусів";
    }

    public boolean можна_повернути() {
        return true;
    }
}

public class Main {
    public static void main(String[] args) {
        // Створення замовлення
        Замовлення замовлення = new Замовлення("1024");

        // Додавання позицій
        Позиція борщ = new Позиція("Борщ", Гроші.valueOf("UAH", 150.00), 2);
        Позиція пампушки = new Позиція("Пампушки", Гроші.valueOf("UAH", 85.00), 1);

        замовлення.додати(борщ);
        замовлення.додати(пампушки);

        // Оформлення замовлення
        замовлення.оформити();

        // Виведення суми
        System.out.println("Сума замовлення: " + замовлення.сума());

        // Знижка 10% від 300.00
        ПравилоЗнижки знижкаВідСуми = new ЗнижкаВідСуми(Гроші.valueOf("UAH", 300.00), 10);
        System.out.println("Сума зі знижкою: " + замовлення.до_сплати(знижкаВідСуми));

        // Без знижки
        ПравилоЗнижки безЗнижки = new БезЗнижки();
        System.out.println("Сума без знижки: " + замовлення.до_сплати(безЗнижки));

        // Спроба додати позицію після оформлення
        try {
            замовлення.додати(new Позиція("Салат", Гроші.valueOf("UAH", 100.00), 1));
        } catch (IllegalStateException e) {
            System.out.println("Помилка: " + e.getMessage());
        }

        // Опис і можливість повернення для картки
        Оплата картка = new Картка("**** 4242");
        System.out.println("Опис картки: " + картка.опис());
        System.out.println("Можна повернути картку? " + картка.можна_повернути());

        // Опис і можливість повернення для готівки
        Оплата готівка = new Готівка();
        System.out.println("Опис готівки: " + готівка.опис());
        System.out.println("Можна повернути готівку? " + готівка.можна_повернути());

        // Опис і можливість повернення для бонусів
        Оплата бонуси = new Бонуси(500);
        System.out.println("Опис бонусів: " + бонуси.опис());
        System.out.println("Можна повернути бонуси? " + бонуси.можна_повернути());

        // Перевірка рівності Гроші
        Гроші гроші1 = Гроші.valueOf("UAH", 100);
        Гроші гроші2 = Гроші.valueOf("UAH", 100);
        System.out.println("Гроші1 == Гроші2? " + (гроші1.equals(гроші2)));
    }
}
